"""GET/POST /api/v1/guards, PATCH/DELETE /api/v1/guards/{guard_id} —
specs/004-graphite-workspace-redesign contracts/skills-guards-api.md.

Same CurrentUser-gated, ownership-filtered shape as app/routers/skills.py — see that
module's docstring for the rationale (constitution Principle IX).
"""

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db.models.guard import Guard
from app.dependencies import CurrentUser, DbSession
from app.schemas.guard import GuardCreate, GuardListResponse, GuardOut, GuardUpdate

router = APIRouter(prefix="/api/v1/guards", tags=["guards"])


def _get_owned_guard(db: DbSession, owner_id: str, guard_id: str) -> Guard:
    try:
        parsed_id = uuid.UUID(guard_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Guard not found.") from None
    guard = db.execute(
        select(Guard).where(Guard.guard_id == parsed_id, Guard.owner_id == owner_id)
    ).scalar_one_or_none()
    if guard is None:
        raise HTTPException(status_code=404, detail="Guard not found.")
    return guard


@router.get("", response_model=GuardListResponse)
def list_guards(db: DbSession, owner_id: CurrentUser) -> GuardListResponse:
    guards = db.execute(
        select(Guard).where(Guard.owner_id == owner_id).order_by(Guard.created_at)
    ).scalars().all()
    return GuardListResponse(items=[GuardOut.model_validate(g) for g in guards])


@router.post("", response_model=GuardOut, status_code=201)
def create_guard(payload: GuardCreate, db: DbSession, owner_id: CurrentUser) -> GuardOut:
    guard = Guard(
        owner_id=owner_id,
        name=payload.name,
        rule=payload.rule,
        behavior=payload.behavior,
        enabled=payload.enabled,
    )
    db.add(guard)
    db.commit()
    db.refresh(guard)
    return GuardOut.model_validate(guard)


@router.patch("/{guard_id}", response_model=GuardOut)
def update_guard(
    guard_id: str, payload: GuardUpdate, db: DbSession, owner_id: CurrentUser
) -> GuardOut:
    guard = _get_owned_guard(db, owner_id, guard_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(guard, field, value)
    db.commit()
    db.refresh(guard)
    return GuardOut.model_validate(guard)


@router.delete("/{guard_id}", status_code=204)
def delete_guard(guard_id: str, db: DbSession, owner_id: CurrentUser) -> None:
    guard = _get_owned_guard(db, owner_id, guard_id)
    db.delete(guard)
    db.commit()
