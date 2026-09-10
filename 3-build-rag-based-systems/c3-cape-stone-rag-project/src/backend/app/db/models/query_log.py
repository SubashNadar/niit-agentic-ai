"""QueryLog: one row per routing decision (STRATEGY.md §4 Stage 4), the durable record
that a future ragas/langfuse eval harness (Phase 2) would consume to catch routing drift.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Float, Integer, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RouteType(StrEnum):
    RAG = "RAG"
    SQL = "SQL"
    HYBRID = "HYBRID"
    CLARIFY = "CLARIFY"


class QueryLog(Base):
    __tablename__ = "query_logs"

    query_log_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # specs/004-graphite-workspace-redesign: the Auth0 subject id when CurrentUser
    # resolves one, NULL for anonymous/offline queries — mirrors Paper.owner_session_id's
    # existing nullable pattern for the shared seeded corpus.
    owner_id: Mapped[str | None] = mapped_column(Text)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    route: Mapped[RouteType] = mapped_column(SAEnum(RouteType, name="route_type"))
    confidence: Mapped[float | None] = mapped_column(Float)
    entities: Mapped[dict] = mapped_column(JSONB, default=dict)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
