"""Request/response schemas for POST /api/v1/query and /api/v1/query/stream.

This is the structured contract referenced by constitution.md Principle III: every
generation response — streamed or not — conforms to this shape. The SSE event models in
app/services/streaming/events.py mirror these field names exactly; the two must never
drift apart (locked by tests/backend/test_sse_events_contract.py).
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class RouteUsed(StrEnum):
    RAG = "RAG"
    SQL = "SQL"
    HYBRID = "HYBRID"
    CLARIFY = "CLARIFY"


class CitationStatus(StrEnum):
    confirmed = "confirmed"
    unverified = "unverified"


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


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
