"""GET/POST /api/v1/skills, PATCH/DELETE /api/v1/skills/{skill_id} —
specs/004-graphite-workspace-redesign contracts/skills-guards-api.md.

Every route requires `CurrentUser` (constitution Principle IX: data-ownership gates fail
closed, never open) — a missing/invalid Auth0 token is a real 401 here, unlike every
fail-open gate elsewhere in this app. Every query is filtered by `owner_id`, never a
post-fetch filter, and a foreign-owned id 404s exactly like an unknown one (never a 403
that would leak existence) — the same session-isolation convention
`app/routers/uploads.py` already uses for `X-Session-Id`, applied to this new identity
axis.
"""

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db.models.skill import Skill
from app.dependencies import CurrentUser, DbSession
from app.schemas.skill import SkillCreate, SkillListResponse, SkillOut, SkillUpdate

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])


def _get_owned_skill(db: DbSession, owner_id: str, skill_id: str) -> Skill:
    try:
        parsed_id = uuid.UUID(skill_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Skill not found.") from None
    skill = db.execute(
        select(Skill).where(Skill.skill_id == parsed_id, Skill.owner_id == owner_id)
    ).scalar_one_or_none()
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found.")
    return skill


@router.get("", response_model=SkillListResponse)
def list_skills(db: DbSession, owner_id: CurrentUser) -> SkillListResponse:
    skills = db.execute(
        select(Skill).where(Skill.owner_id == owner_id).order_by(Skill.created_at)
    ).scalars().all()
    return SkillListResponse(items=[SkillOut.model_validate(s) for s in skills])


@router.post("", response_model=SkillOut, status_code=201)
def create_skill(payload: SkillCreate, db: DbSession, owner_id: CurrentUser) -> SkillOut:
    skill = Skill(
        owner_id=owner_id,
        name=payload.name,
        instructions=payload.instructions,
        enabled=payload.enabled,
    )
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return SkillOut.model_validate(skill)


@router.patch("/{skill_id}", response_model=SkillOut)
def update_skill(
    skill_id: str, payload: SkillUpdate, db: DbSession, owner_id: CurrentUser
) -> SkillOut:
    skill = _get_owned_skill(db, owner_id, skill_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(skill, field, value)
    db.commit()
    db.refresh(skill)
    return SkillOut.model_validate(skill)


@router.delete("/{skill_id}", status_code=204)
def delete_skill(skill_id: str, db: DbSession, owner_id: CurrentUser) -> None:
    skill = _get_owned_skill(db, owner_id, skill_id)
    db.delete(skill)
    db.commit()
