"""Guard: a user-authored content rule evaluated against every generated answer, in
addition to (never instead of) the fixed pipeline guardrails — specs/004-graphite-
workspace-redesign. Owned by the Auth0 subject id that created it (constitution
Principle IX); never visible to another owner.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Integer, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GuardBehavior(StrEnum):
    refuse = "refuse"
    warn = "warn"


class Guard(Base):
    __tablename__ = "guards"

    guard_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[str] = mapped_column(Text, index=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    rule: Mapped[str] = mapped_column(Text, nullable=False)
    behavior: Mapped[GuardBehavior] = mapped_column(
        SAEnum(GuardBehavior, name="guard_behavior"), default=GuardBehavior.refuse
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Incremented each time this Guard is actually evaluated against an answer
    # (app/services/guardrails/guard_resolution.py) — real usage, not a click counter.
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now())
