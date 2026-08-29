"""GET /api/v1/escalations (default: pending-only listing) and
POST /api/v1/escalations/{id}/resolve — the human-handoff queue (STRATEGY.md §7).
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.db.models.escalation import Escalation, EscalationStatus
from app.dependencies import DbSession

router = APIRouter(prefix="/api/v1/escalations", tags=["escalations"])


class EscalationOut(BaseModel):
    escalation_id: uuid.UUID
    status: EscalationStatus
    final_answer_attempt: str | None
    failed_guardrails: list[str]
    routing_trace: dict
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}


@router.get("", response_model=list[EscalationOut])
def list_escalations(
    db: DbSession,
    status: Annotated[EscalationStatus | None, Query()] = EscalationStatus.pending,
) -> list[Escalation]:
    stmt = select(Escalation).order_by(Escalation.created_at.desc())
    if status is not None:
        stmt = stmt.where(Escalation.status == status)
    return list(db.execute(stmt).scalars().all())


@router.post("/{escalation_id}/resolve", response_model=EscalationOut)
def resolve_escalation(db: DbSession, escalation_id: uuid.UUID) -> Escalation:
    escalation = db.get(Escalation, escalation_id)
    if escalation is None:
        raise HTTPException(status_code=404, detail=f"Escalation {escalation_id} not found")
    escalation.status = EscalationStatus.resolved
    escalation.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(escalation)
    return escalation
