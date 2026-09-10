"""Resolve a chat's attached Guard ids into enabled Guard rows — specs/004-graphite-
workspace-redesign, mirrors app/services/generation/skill_resolution.py exactly (same
never-trust-client-ids, silently-drop-unknown-or-foreign-or-disabled resolution rule).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.guard import Guard


def resolve_enabled_guards(db: Session, owner_id: str | None, guard_ids: list[str]) -> list[Guard]:
    if not owner_id or not guard_ids:
        return []

    parsed_ids = []
    for guard_id in guard_ids:
        try:
            parsed_ids.append(uuid.UUID(guard_id))
        except ValueError:
            continue
    if not parsed_ids:
        return []

    guards = list(
        db.execute(
            select(Guard).where(
                Guard.guard_id.in_(parsed_ids),
                Guard.owner_id == owner_id,
                Guard.enabled.is_(True),
            )
        ).scalars()
    )
    for guard in guards:
        guard.usage_count += 1
    if guards:
        db.commit()
    return guards
