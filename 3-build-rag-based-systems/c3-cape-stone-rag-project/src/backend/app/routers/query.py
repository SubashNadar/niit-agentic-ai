"""POST /api/v1/query (non-streaming) and POST /api/v1/query/stream (SSE).

Both endpoints share the same underlying routing/retrieval/generation/guardrail service
functions (app/services/routing, retrieval, generation, guardrails) so the two can never
silently diverge in behavior — only in whether the answer is assembled incrementally
(stream) or all at once (non-stream) before being returned.
"""

import logging
import time

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.config import scoped_settings
from app.db.models.escalation import Escalation
from app.db.models.paper import Paper, UploadStatus
from app.dependencies import AiPermission, AppSettings, DbSession, OptionalCurrentUserId, SessionId
from app.schemas.query import AnswerMode, QueryRequest, QueryResponse, RouteUsed, SourceOut
from app.services.analytics.query_logging import record_query_log
from app.services.generation.skill_resolution import resolve_skill_instructions
from app.services.generation.synthesizer import build_citation_drafts, synthesize_full_answer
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
from app.services.streaming.stream_query import build_contextual_query, stream_query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/query", tags=["query"])


def _paper_titles(db, paper_ids: list[int]) -> dict[int, str]:
    if not paper_ids:
        return {}
    stmt = select(Paper.paper_id, Paper.title).where(Paper.paper_id.in_(paper_ids))
    rows = db.execute(stmt).all()
    return {row[0]: row[1] for row in rows}


def _ready_session_upload_ids(db, session_id: str | None) -> list[int]:
    if not session_id:
        return []
    return list(
        db.execute(
            select(Paper.paper_id).where(
                Paper.owner_session_id == session_id,
                Paper.upload_status == UploadStatus.ready,
            )
        ).scalars()
    )


@router.post("", response_model=QueryResponse)
def query(
    payload: QueryRequest,
    db: DbSession,
    settings: AppSettings,
    ai_permission: AiPermission,
    owner_id: OptionalCurrentUserId,
    session_id: SessionId = None,
) -> QueryResponse:
    request_start = time.perf_counter()
    eff_settings = scoped_settings(settings, ai_permission)
    answer_mode = AnswerMode.full_ai if eff_settings.has_azure_openai else AnswerMode.fallback

    contextual_query = build_contextual_query(payload.query, payload.conversation)
    ready_upload_ids = _ready_session_upload_ids(db, session_id)
    # Route on the raw current-turn query, not contextual_query — see the matching
    # comment in stream_query.py for why routing must not see prior-turn text.
    decision = route_query(
        payload.query,
        eff_settings,
        allow_low_confidence_rag=bool(ready_upload_ids),
    )

    if decision.route == "CLARIFY":
        record_query_log(
            db,
            owner_id=owner_id,
            query_text=payload.query,
            route=decision.route,
            confidence=decision.confidence,
            latency_ms=int((time.perf_counter() - request_start) * 1000),
        )
        return QueryResponse(
            answer=(
                "I'm not confident enough about how to answer that from the corpus. "
                "Could you clarify which papers, authors, or time range you're "
                "interested in?"
            ),
            citations=[],
            confidence=decision.confidence,
            route_used=RouteUsed.CLARIFY,
            sources=[],
            answer_mode=answer_mode,
        )

    if decision.route == "SQL":
        answer, source_papers = resolve_sql_answer(
            db, contextual_query, decision.entities.years, session_id
        )
        record_query_log(
            db,
            owner_id=owner_id,
            query_text=payload.query,
            route=decision.route,
            confidence=decision.confidence,
            latency_ms=int((time.perf_counter() - request_start) * 1000),
            retrieved_count=len(source_papers),
        )
        return QueryResponse(
            answer=answer,
            citations=[],
            confidence=decision.confidence,
            route_used=RouteUsed.SQL,
            sources=[
                SourceOut(paper_id=p.paper_id, title=p.title, score=1.0) for p in source_papers
            ],
            answer_mode=answer_mode,
        )

    paper_ids: list[int] | None = None
    if payload.paper_ids:
        # Explicit knowledge-scope selection wins over the automatic heuristics below.
        paper_ids = payload.paper_ids
    elif decision.route == "HYBRID":
        paper_ids = candidate_paper_ids(
            db,
            decision.entities.years,
            decision.entities.authors,
            decision.entities.topics,
            session_id,
        )
    elif decision.route == "RAG" and "session-upload context" in decision.reasoning:
        paper_ids = ready_upload_ids

    query_embedding = embed_text(contextual_query, eff_settings)
    dense_results = vector_search_chunks(
        db, query_embedding, session_id, paper_ids=paper_ids, limit=30
    )
    sparse_results = keyword_search_chunks(
        db, contextual_query, session_id, paper_ids=paper_ids, limit=30
    )
    fused = reciprocal_rank_fusion(dense_results, sparse_results, top_n=30)
    reranked = rerank_chunks(contextual_query, fused, eff_settings, top_n=8)
    filtered_chunks, _relevance_result = filter_relevant_chunks(
        contextual_query, reranked, settings.relevance_floor_score
    )

    score_by_chunk_id = {str(c.chunk_id): s for c, s in reranked}
    titles = _paper_titles(db, [c.paper_id for c in filtered_chunks])
    sources = [
        SourceOut(
            paper_id=c.paper_id,
            title=titles.get(c.paper_id, "Unknown"),
            score=round(score_by_chunk_id.get(str(c.chunk_id), 0.0), 4),
        )
        for c in filtered_chunks
    ]

    skill_instructions = resolve_skill_instructions(db, owner_id, payload.skill_ids)
    answer = synthesize_full_answer(
        contextual_query, filtered_chunks, eff_settings, skill_instructions
    )
    citation_drafts = build_citation_drafts(filtered_chunks)
    retrieved_paper_ids = {c.paper_id for c in filtered_chunks}
    enabled_guards = resolve_enabled_guards(db, owner_id, payload.guard_ids)
    verified_citations, pipeline_result = run_post_generation_guardrails(
        answer, citation_drafts, retrieved_paper_ids, decision.route, eff_settings, enabled_guards
    )

    if pipeline_result.escalate:
        escalation = Escalation(
            conversation=[{"role": "user", "content": payload.query}],
            final_answer_attempt=answer,
            retrieved_sources=[s.model_dump() for s in sources],
            failed_guardrails=pipeline_result.failed_guardrails,
            routing_trace={"route": decision.route, "confidence": decision.confidence},
            suggested_reviewer_expertise=[],
        )
        db.add(escalation)
        db.commit()
        notify_escalation(escalation, settings)
        create_jira_issue(escalation, settings)

    record_query_log(
        db,
        owner_id=owner_id,
        query_text=payload.query,
        route=decision.route,
        confidence=pipeline_result.final_confidence,
        latency_ms=int((time.perf_counter() - request_start) * 1000),
        retrieved_count=len(filtered_chunks),
        context_tokens=sum(len(c.content) for c in filtered_chunks) // 4,
        guardrail_results=pipeline_result.results,
    )
    return QueryResponse(
        answer=answer,
        citations=verified_citations,
        confidence=pipeline_result.final_confidence,
        route_used=RouteUsed(decision.route),
        sources=sources,
        answer_mode=answer_mode,
        guardrails=pipeline_result.results,
    )


@router.post("/stream")
async def query_stream(
    payload: QueryRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    ai_permission: AiPermission,
    owner_id: OptionalCurrentUserId,
    session_id: SessionId = None,
):
    async def event_source():
        for sse_line in stream_query(
            db,
            payload.query,
            settings,
            ai_permission,
            session_id,
            payload.conversation,
            owner_id,
            payload.skill_ids,
            payload.guard_ids,
            payload.paper_ids,
        ):
            if await request.is_disconnected():
                logger.info("Client disconnected mid-stream; aborting generation.")
                break
            yield sse_line

    return StreamingResponse(event_source(), media_type="text/event-stream")
