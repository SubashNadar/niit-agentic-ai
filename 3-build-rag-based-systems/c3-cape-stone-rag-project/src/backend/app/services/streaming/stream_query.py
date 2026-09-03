"""Orchestrates routing -> retrieval -> generation -> guardrails as an SSE event
generator for POST /api/v1/query/stream (STRATEGY.md §6).

Cancellation: the router (app/routers/query.py) is responsible for checking
`request.is_disconnected()` between yields and stopping iteration of this generator —
this module just needs to be a plain generator (no background task) so that stopping
iteration is enough to abort generation and never burn further LLM tokens on an
abandoned request.
"""

from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, scoped_settings
from app.db.models.escalation import Escalation
from app.db.models.paper import Paper
from app.schemas.query import AnswerMode
from app.services.generation.llm_client import generate_tokens
from app.services.generation.synthesizer import build_citation_drafts
from app.services.generation.token_estimate import estimate_tokens
from app.services.guardrails.pipeline import filter_relevant_chunks, run_post_generation_guardrails
from app.services.retrieval.embeddings import embed_text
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


def _create_escalation(
    db: Session,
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


def stream_query(
    db: Session,
    query: str,
    settings: Settings,
    ai_permission: bool = False,
    owner_session_id: str | None = None,
) -> Iterator[str]:
    # specs/003-auth0-access-tier, research.md item 1: a single, request-scoped
    # settings clone gates every Azure-OpenAI-backed call below via the existing
    # settings.has_azure_openai branches in route_query/embed_text/generate_tokens —
    # no other change needed to those functions. answer_mode reports what actually
    # happened this request, not merely whether permission was granted (research.md
    # item 6).
    eff_settings = scoped_settings(settings, ai_permission)
    answer_mode = AnswerMode.full_ai if eff_settings.has_azure_openai else AnswerMode.fallback

    decision = route_query(query, eff_settings)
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
            db, query, decision.entities.years, owner_session_id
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
        yield to_sse_line(
            "done",
            DoneEvent(
                final_confidence=decision.confidence,
                answer_mode=answer_mode,
                context_tokens=estimate_tokens(query) + estimate_tokens(answer),
            ),
        )
        return

    # RAG or HYBRID: hybrid dense+sparse retrieval, optionally constrained to a
    # SQL-derived candidate paper set for HYBRID (STRATEGY §4 Stage 3).
    paper_ids: list[int] | None = None
    if decision.route == "HYBRID":
        paper_ids = candidate_paper_ids(
            db,
            decision.entities.years,
            decision.entities.authors,
            decision.entities.topics,
            owner_session_id,
        )

    query_embedding = embed_text(query, eff_settings)
    dense_results = vector_search_chunks(
        db, query_embedding, owner_session_id, paper_ids=paper_ids, limit=30
    )
    sparse_results = keyword_search_chunks(
        db, query, owner_session_id, paper_ids=paper_ids, limit=30
    )
    candidate_paper_count = len(
        {c.paper_id for c, _ in dense_results} | {c.paper_id for c, _ in sparse_results}
    )
    yield to_sse_line(
        "retrieval_started", RetrievalStartedEvent(candidate_papers=candidate_paper_count)
    )

    fused = reciprocal_rank_fusion(dense_results, sparse_results, top_n=8)
    filtered_chunks, _relevance_result = filter_relevant_chunks(
        fused, settings.relevance_floor_score
    )

    score_by_chunk_id = {str(c.chunk_id): s for c, s in fused}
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

    answer_parts: list[str] = []
    for token_text in generate_tokens(query, [c.content for c in filtered_chunks], eff_settings):
        answer_parts.append(token_text)
        yield to_sse_line("token", TokenEvent(text=token_text))
    answer = "".join(answer_parts)

    citation_drafts = build_citation_drafts(filtered_chunks)
    retrieved_paper_ids = {c.paper_id for c in filtered_chunks}
    verified_citations, pipeline_result = run_post_generation_guardrails(
        answer, citation_drafts, retrieved_paper_ids, decision.route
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
            query,
            answer,
            sources,
            pipeline_result.failed_guardrails,
            decision.route,
            decision.confidence,
        )

    context_tokens = (
        estimate_tokens(query)
        + sum(estimate_tokens(c.content) for c in filtered_chunks)
        + estimate_tokens(answer)
    )
    yield to_sse_line(
        "done",
        DoneEvent(
            final_confidence=pipeline_result.final_confidence,
            answer_mode=answer_mode,
            context_tokens=context_tokens,
        ),
    )
