"""Resolve a chat's attached Skill ids into instruction text — specs/004-graphite-
workspace-redesign contracts/query-response-extension.md.

Client-supplied `skill_ids` are never trusted as-is: every id is re-resolved against the
requesting user's own rows, and any id that's unknown, disabled, or owned by someone else
is silently dropped rather than erroring the whole query (a stale/removed Skill
attachment must not break asking a question).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.skill import Skill


def resolve_skill_instructions(
    db: Session, owner_id: str | None, skill_ids: list[str]
) -> list[str]:
    if not owner_id or not skill_ids:
        return []

    parsed_ids = []
    for skill_id in skill_ids:
        try:
            parsed_ids.append(uuid.UUID(skill_id))
        except ValueError:
            continue
    if not parsed_ids:
        return []

    skills = db.execute(
        select(Skill).where(
            Skill.skill_id.in_(parsed_ids),
            Skill.owner_id == owner_id,
            Skill.enabled.is_(True),
        )
    ).scalars().all()
    for skill in skills:
        skill.usage_count += 1
    if skills:
        db.commit()
    return [s.instructions for s in skills]
