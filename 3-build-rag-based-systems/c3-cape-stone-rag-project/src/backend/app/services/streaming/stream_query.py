"""Orchestrates routing -> retrieval -> generation -> guardrails as an SSE event
generator for POST /api/v1/query/stream (STRATEGY.md §6).

Cancellation: the router (app/routers/query.py) is responsible for checking
`request.is_disconnected()` between yields and stopping iteration of this generator —
this module just needs to be a plain generator (no background task) so that stopping
iteration is enough to abort generation and never burn further LLM tokens on an
abandoned request.
"""

import time
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, scoped_settings
from app.db.models.escalation import Escalation
from app.db.models.paper import Paper, UploadStatus
from app.schemas.query import AnswerMode, ConversationMessage
from app.services.analytics.query_logging import record_query_log
from app.services.generation.llm_client import generate_tokens
from app.services.generation.skill_resolution import resolve_skill_instructions
from app.services.generation.synthesizer import build_citation_drafts
from app.services.generation.token_estimate import estimate_tokens
from app.services.guardrails.guard_resolution import resolve_enabled_guards
from app.services.guardrails.pipeline import filter_relevant_chunks, run_post_generation_guardrails
from app.services.integrations.jira_client import create_jira_issue
from app.services.integrations.notifications import notify_escalation
from app.services.retrieval.embeddings import embed_text
from app.services.retrieval.reranker import rerank_chunks
from app.services.retrieval.sql_retriever import (
    candidate_paper_ids,
    keyword_search_chunks,
    resolve_sql_answer,
)
from app.services.retrieval.vector_retriever import reciprocal_rank_fusion, vector_search_chunks
from app.services.routing.router import route_query
from app.services.streaming.events import (
    CitationVerifiedEvent,
    DoneEvent,
    GuardrailFlagEvent,
    RetrievalStartedEvent,
    RoutingDecisionEvent,
    SourceItem,
    SourcesRetrievedEvent,
    TokenEvent,
    to_sse_line,
)


def _paper_titles(db: Session, paper_ids: list[int]) -> dict[int, str]:
    if not paper_ids:
        return {}
    stmt = select(Paper.paper_id, Paper.title).where(Paper.paper_id.in_(paper_ids))
    rows = db.execute(stmt).all()
    return {row[0]: row[1] for row in rows}


def _ready_session_upload_ids(db: Session, owner_session_id: str | None) -> list[int]:
    if not owner_session_id:
        return []
    return list(
        db.execute(
            select(Paper.paper_id).where(
                Paper.owner_session_id == owner_session_id,
                Paper.upload_status == UploadStatus.ready,
            )
        ).scalars()
    )


def _create_escalation(
    db: Session,
    settings: Settings,
    query: str,
    answer: str,
    sources: list[SourceItem],
    failed_guardrails: list[str],
    route: str,
    confidence: float,
) -> None:
    escalation = Escalation(
        conversation=[{"role": "user", "content": query}],
        final_answer_attempt=answer,
        retrieved_sources=[s.model_dump() for s in sources],
        failed_guardrails=failed_guardrails,
        routing_trace={"route": route, "confidence": confidence},
        suggested_reviewer_expertise=[],
    )
    db.add(escalation)
    db.commit()
    notify_escalation(escalation, settings)
    create_jira_issue(escalation, settings)


def build_contextual_query(query: str, conversation: list[ConversationMessage]) -> str:
    """Compact recent history into the query text used by routing/retrieval/generation.

    This is intentionally request-scoped: the frontend owns the visible thread, and the
    backend uses only the bounded history sent with this request. Keeping the current
    question last gives both keyword search and the LLM the strongest local signal.
    """
    if not conversation:
        return query
    recent = conversation[-8:]
    lines = ["Conversation so far:"]
    for message in recent:
        content = " ".join(message.content.split())
        lines.append(f"{message.role}: {content[:700]}")
    lines.append(f"Current question: {query}")
    return "\n".join(lines)


def stream_query(
    db: Session,
    query: str,
    settings: Settings,
    ai_permission: bool = False,
    owner_session_id: str | None = None,
    conversation: list[ConversationMessage] | None = None,
    owner_id: str | None = None,
    skill_ids: list[str] | None = None,
    guard_ids: list[str] | None = None,
    explicit_paper_ids: list[int] | None = None,
) -> Iterator[str]:
    request_start = time.perf_counter()
    # specs/003-auth0-access-tier, research.md item 1: a single, request-scoped
    # settings clone gates every Azure-OpenAI-backed call below via the existing
    # settings.has_azure_openai branches in route_query/embed_text/generate_tokens —
    # no other change needed to those functions. answer_mode reports what actually
    # happened this request, not merely whether permission was granted (research.md
    # item 6).
    eff_settings = scoped_settings(settings, ai_permission)
    answer_mode = AnswerMode.full_ai if eff_settings.has_azure_openai else AnswerMode.fallback

    contextual_query = build_contextual_query(query, conversation or [])
    ready_upload_ids = _ready_session_upload_ids(db, owner_session_id)
    # Route on the raw current-turn query, not contextual_query: Stage 1's regex
    # short-circuit and Stage 2's offline keyword classifier both scan their whole
    # input, so a SQL-flavored earlier turn embedded in the conversation history
    # would otherwise hijack routing for an unrelated later question.
    decision = route_query(
        query,
        eff_settings,
        allow_low_confidence_rag=bool(ready_upload_ids),
    )
    yield to_sse_line(
        "routing_decision",
        RoutingDecisionEvent(route=decision.route, confidence=decision.confidence),
    )

    if decision.route == "CLARIFY":
        yield to_sse_line("retrieval_started", RetrievalStartedEvent(candidate_papers=0))
        yield to_sse_line("sources_retrieved", SourcesRetrievedEvent(sources=[]))
        clarify_text = (
            "I'm not confident enough about how to answer that from the corpus. Could "
            "you clarify which papers, authors, or time range you're interested in?"
        )
        for word in clarify_text.split(" "):
            yield to_sse_line("token", TokenEvent(text=word + " "))
        record_query_log(
            db,
            owner_id=owner_id,
            query_text=query,
            route=decision.route,
            confidence=decision.confidence,
            latency_ms=int((time.perf_counter() - request_start) * 1000),
        )
        yield to_sse_line(
            "done",
            DoneEvent(
                final_confidence=decision.confidence,
                answer_mode=answer_mode,
                context_tokens=estimate_tokens(query) + estimate_tokens(clarify_text),
            ),
        )
        return

    if decision.route == "SQL":
        answer, source_papers = resolve_sql_answer(
            db, contextual_query, decision.entities.years, owner_session_id
        )
        yield to_sse_line(
            "retrieval_started", RetrievalStartedEvent(candidate_papers=len(source_papers))
        )
        sources = [
            SourceItem(paper_id=p.paper_id, title=p.title, score=1.0) for p in source_papers
        ]
        yield to_sse_line("sources_retrieved", SourcesRetrievedEvent(sources=sources))
        for word in answer.split(" "):
            yield to_sse_line("token", TokenEvent(text=word + " "))
        # SQL answers are exact metadata lookups, not chunk-grounded claims — no
        # citation_verified/guardrail_flag events to emit, confidence stays at the
        # router's confidence for this deterministic path.
        record_query_log(
            db,
            owner_id=owner_id,
            query_text=query,
            route=decision.route,
            confidence=decision.confidence,
            latency_ms=int((time.perf_counter() - request_start) * 1000),
            retrieved_count=len(source_papers),
        )
        yield to_sse_line(
            "done",
            DoneEvent(
                final_confidence=decision.confidence,
                answer_mode=answer_mode,
                context_tokens=estimate_tokens(contextual_query) + estimate_tokens(answer),
            ),
        )
        return

    # RAG or HYBRID: hybrid dense+sparse retrieval, optionally constrained to a
    # SQL-derived candidate paper set for HYBRID (STRATEGY §4 Stage 3).
    paper_ids: list[int] | None = None
    if explicit_paper_ids:
        # Explicit knowledge-scope selection wins over the automatic heuristics below.
        paper_ids = explicit_paper_ids
    elif decision.route == "HYBRID":
        paper_ids = candidate_paper_ids(
            db,
            decision.entities.years,
            decision.entities.authors,
            decision.entities.topics,
            owner_session_id,
        )
    elif decision.route == "RAG" and "session-upload context" in decision.reasoning:
        paper_ids = ready_upload_ids

    query_embedding = embed_text(contextual_query, eff_settings)
    dense_results = vector_search_chunks(
        db, query_embedding, owner_session_id, paper_ids=paper_ids, limit=30
    )
    sparse_results = keyword_search_chunks(
        db, contextual_query, owner_session_id, paper_ids=paper_ids, limit=30
    )
    candidate_paper_count = len(
        {c.paper_id for c, _ in dense_results} | {c.paper_id for c, _ in sparse_results}
    )
    yield to_sse_line(
        "retrieval_started", RetrievalStartedEvent(candidate_papers=candidate_paper_count)
    )

    fused = reciprocal_rank_fusion(dense_results, sparse_results, top_n=30)
    reranked = rerank_chunks(contextual_query, fused, eff_settings, top_n=8)
    filtered_chunks, _relevance_result = filter_relevant_chunks(
        contextual_query, reranked, settings.relevance_floor_score
    )

    score_by_chunk_id = {str(c.chunk_id): s for c, s in reranked}
    titles = _paper_titles(db, [c.paper_id for c in filtered_chunks])
    sources = [
        SourceItem(
            paper_id=c.paper_id,
            title=titles.get(c.paper_id, "Unknown"),
            score=round(score_by_chunk_id.get(str(c.chunk_id), 0.0), 4),
        )
        for c in filtered_chunks
    ]
    yield to_sse_line("sources_retrieved", SourcesRetrievedEvent(sources=sources))

    skill_instructions = resolve_skill_instructions(db, owner_id, skill_ids or [])
    answer_parts: list[str] = []
    for token_text in generate_tokens(
        contextual_query, [c.content for c in filtered_chunks], eff_settings, skill_instructions
    ):
        answer_parts.append(token_text)
        yield to_sse_line("token", TokenEvent(text=token_text))
    answer = "".join(answer_parts)

    citation_drafts = build_citation_drafts(filtered_chunks)
    retrieved_paper_ids = {c.paper_id for c in filtered_chunks}
    enabled_guards = resolve_enabled_guards(db, owner_id, guard_ids or [])
    verified_citations, pipeline_result = run_post_generation_guardrails(
        answer, citation_drafts, retrieved_paper_ids, decision.route, eff_settings, enabled_guards
    )
    for citation in verified_citations:
        if citation.status.value == "confirmed":
            yield to_sse_line(
                "citation_verified",
                CitationVerifiedEvent(
                    claim=citation.claim, node_id=citation.node_id, status=citation.status.value
                ),
            )
        else:
            yield to_sse_line(
                "guardrail_flag",
                GuardrailFlagEvent(claim=citation.claim, status=citation.status.value),
            )

    if pipeline_result.escalate:
        _create_escalation(
            db,
            settings,
            query,
            answer,
            sources,
            pipeline_result.failed_guardrails,
            decision.route,
            decision.confidence,
        )

    context_tokens = (
        estimate_tokens(contextual_query)
        + sum(estimate_tokens(c.content) for c in filtered_chunks)
        + estimate_tokens(answer)
    )
    record_query_log(
        db,
        owner_id=owner_id,
        query_text=query,
        route=decision.route,
        confidence=pipeline_result.final_confidence,
        latency_ms=int((time.perf_counter() - request_start) * 1000),
        retrieved_count=len(filtered_chunks),
        context_tokens=context_tokens,
        guardrail_results=pipeline_result.results,
    )
    yield to_sse_line(
        "done",
        DoneEvent(
            final_confidence=pipeline_result.final_confidence,
            answer_mode=answer_mode,
            context_tokens=context_tokens,
            guardrails=pipeline_result.results,
        ),
    )
