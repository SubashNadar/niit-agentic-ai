"""Escalation: the human-handoff queue, STRATEGY.md §7. Created when the citation-
grounding guardrail fails after one regeneration attempt, when routing confidence stays
low across a clarification round, or on explicit user request for a human reviewer.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EscalationStatus(StrEnum):
    pending = "pending"
    in_review = "in_review"
    resolved = "resolved"


class Escalation(Base):
    __tablename__ = "escalations"

    escalation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    status: Mapped[EscalationStatus] = mapped_column(
        SAEnum(EscalationStatus, name="escalation_status"), default=EscalationStatus.pending
    )
    conversation: Mapped[list] = mapped_column(JSONB, default=list)
    final_answer_attempt: Mapped[str | None] = mapped_column(Text)
    retrieved_sources: Mapped[list] = mapped_column(JSONB, default=list)
    failed_guardrails: Mapped[list] = mapped_column(JSONB, default=list)
    routing_trace: Mapped[dict] = mapped_column(JSONB, default=dict)
    suggested_reviewer_expertise: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Reviewer's corrected/approved answer and rationale, captured on resolution
    # (STRATEGY.md §7: "the corrected answer is stored back as a verified QA pair").
    resolution_answer: Mapped[str | None] = mapped_column(Text)
    resolution_notes: Mapped[str | None] = mapped_column(Text)
