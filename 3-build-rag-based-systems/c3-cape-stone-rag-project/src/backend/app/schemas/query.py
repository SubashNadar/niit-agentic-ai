"""Request/response schemas for POST /api/v1/query and /api/v1/query/stream.

This is the structured contract referenced by constitution.md Principle III: every
generation response — streamed or not — conforms to this shape. The SSE event models in
app/services/streaming/events.py mirror these field names exactly; the two must never
drift apart (locked by tests/backend/test_sse_events_contract.py).
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.guardrail import GuardrailResult


class RouteUsed(StrEnum):
    RAG = "RAG"
    SQL = "SQL"
    HYBRID = "HYBRID"
    CLARIFY = "CLARIFY"


class CitationStatus(StrEnum):
    confirmed = "confirmed"
    unverified = "unverified"


class AnswerMode(StrEnum):
    """Which generation path actually produced this answer — added by
    specs/003-auth0-access-tier (constitution.md Principle III amendment, v1.2.0).
    Derived from the same effective-settings flag that gated the real generation
    call, never from permission status alone, so it's always truthful even when a
    permitted user still gets `fallback` because Azure OpenAI itself isn't
    configured.
    """

    full_ai = "full_ai"
    fallback = "fallback"


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    conversation: list[ConversationMessage] = Field(default_factory=list, max_length=8)
    # specs/004-graphite-workspace-redesign: ids of the requesting user's own Skills/
    # Guards currently attached to this chat (frontend-tracked, not server-persisted —
    # see data-model.md's Attachment section). Re-resolved server-side against
    # CurrentUser's own rows; any id that's unknown, disabled, or someone else's is
    # silently ignored rather than trusted as-is.
    skill_ids: list[str] = Field(default_factory=list)
    guard_ids: list[str] = Field(default_factory=list)
    # specs/004-graphite-workspace-redesign gap analysis: explicit "knowledge scope" —
    # when non-empty, retrieval (RAG/HYBRID chunk search only, not the SQL route's
    # structured metadata answers) is restricted to exactly these papers, taking
    # precedence over the automatic HYBRID-entity/session-upload scoping below. Empty
    # (the default) preserves today's fully-automatic behavior unchanged. Session
    # isolation (Constitution Principle VI) is enforced independently by the mandatory
    # owner_session_id filter in vector_retriever.py/sql_retriever.py — this list is
    # AND-ed with that filter, never a way to bypass it.
    paper_ids: list[int] = Field(default_factory=list)


class Citation(BaseModel):
    claim: str
    node_id: str
    paper_id: int
    status: CitationStatus


class SourceOut(BaseModel):
    paper_id: int
    title: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation] = []
    confidence: float
    route_used: RouteUsed
    sources: list[SourceOut] = []
    answer_mode: AnswerMode
    # specs/004-graphite-workspace-redesign (constitution Principle III amendment
    # v1.4.0): pass-through of PipelineResult.results — the four built-in guardrails
    # plus one entry per evaluated user Guard. Additive, optional-to-consume.
    guardrails: list[GuardrailResult] = []
