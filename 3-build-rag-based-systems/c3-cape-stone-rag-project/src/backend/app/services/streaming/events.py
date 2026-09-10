"""The SSE event contract — STRATEGY.md §6, verbatim. This is the single source of
truth a parallel frontend implementation (src/frontend/lib/types.ts) is coded against;
field names here must never drift from what's documented. Locked by
tests/backend/test_sse_events_contract.py.

Event sequence emitted by POST /api/v1/query/stream, in order:
  routing_decision  -> retrieval_started -> sources_retrieved -> token* ->
  citation_verified* / guardrail_flag* (interleaved as each claim is checked) -> done
"""

from pydantic import BaseModel

from app.schemas.guardrail import GuardrailResult
from app.schemas.query import AnswerMode


class RoutingDecisionEvent(BaseModel):
    route: str
    confidence: float


class RetrievalStartedEvent(BaseModel):
    candidate_papers: int


class SourceItem(BaseModel):
    paper_id: int
    title: str
    score: float


class SourcesRetrievedEvent(BaseModel):
    sources: list[SourceItem]


class TokenEvent(BaseModel):
    text: str


class CitationVerifiedEvent(BaseModel):
    claim: str
    node_id: str
    status: str


class GuardrailFlagEvent(BaseModel):
    claim: str
    status: str


class DoneEvent(BaseModel):
    final_confidence: float
    answer_mode: AnswerMode
    context_tokens: int
    guardrails: list[GuardrailResult] = []


def to_sse_line(event: str, data: BaseModel) -> str:
    """Serialize one SSE frame: `event: <name>\\ndata: <json>\\n\\n`."""
    return f"event: {event}\ndata: {data.model_dump_json()}\n\n"
