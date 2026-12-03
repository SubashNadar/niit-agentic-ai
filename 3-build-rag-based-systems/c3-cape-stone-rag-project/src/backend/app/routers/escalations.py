"""GET /api/v1/escalations (list), GET /api/v1/escalations/{id} (detail),
POST /api/v1/escalations/{id}/claim, and POST /api/v1/escalations/{id}/resolve — the
human-handoff reviewer queue (STRATEGY.md §7).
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
    conversation: list
    final_answer_attempt: str | None
    retrieved_sources: list
    failed_guardrails: list[str]
    routing_trace: dict
    suggested_reviewer_expertise: list[str]
    resolution_answer: str | None
    resolution_notes: str | None
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}


class ResolveEscalationIn(BaseModel):
    resolution_answer: str | None = None
    resolution_notes: str | None = None


def _get_or_404(db: DbSession, escalation_id: uuid.UUID) -> Escalation:
    escalation = db.get(Escalation, escalation_id)
    if escalation is None:
        raise HTTPException(status_code=404, detail=f"Escalation {escalation_id} not found")
    return escalation


@router.get("", response_model=list[EscalationOut])
def list_escalations(
    db: DbSession,
    status: Annotated[EscalationStatus | None, Query()] = EscalationStatus.pending,
) -> list[Escalation]:
    stmt = select(Escalation).order_by(Escalation.created_at.desc())
    if status is not None:
        stmt = stmt.where(Escalation.status == status)
    return list(db.execute(stmt).scalars().all())


@router.get("/{escalation_id}", response_model=EscalationOut)
def get_escalation(db: DbSession, escalation_id: uuid.UUID) -> Escalation:
    return _get_or_404(db, escalation_id)


@router.post("/{escalation_id}/claim", response_model=EscalationOut)
def claim_escalation(db: DbSession, escalation_id: uuid.UUID) -> Escalation:
    """Move an escalation from `pending` to `in_review` so two reviewers don't work the
    same packet at once. Only valid from `pending` — claiming an already-claimed or
    already-resolved escalation is a conflict, not a silent no-op.
    """
    escalation = _get_or_404(db, escalation_id)
    if escalation.status != EscalationStatus.pending:
        raise HTTPException(
            status_code=409,
            detail=f"Escalation {escalation_id} is already {escalation.status.value}, not pending.",
        )
    escalation.status = EscalationStatus.in_review
    db.commit()
    db.refresh(escalation)
    return escalation


@router.post("/{escalation_id}/resolve", response_model=EscalationOut)
def resolve_escalation(
    db: DbSession, escalation_id: uuid.UUID, payload: ResolveEscalationIn | None = None
) -> Escalation:
    escalation = _get_or_404(db, escalation_id)
    if escalation.status == EscalationStatus.resolved:
        raise HTTPException(
            status_code=409, detail=f"Escalation {escalation_id} is already resolved."
        )
    if payload is not None:
        if payload.resolution_answer is not None:
            escalation.resolution_answer = payload.resolution_answer
        if payload.resolution_notes is not None:
            escalation.resolution_notes = payload.resolution_notes
    escalation.status = EscalationStatus.resolved
    escalation.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(escalation)
    return escalation
