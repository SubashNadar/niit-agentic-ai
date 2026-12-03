"""@pytest.mark.db: specs/004-graphite-workspace-redesign gap analysis — Skill/Guard
usage_count must reflect real application (resolve_skill_instructions /
resolve_enabled_guards), not a fabricated click counter.
"""

import uuid

import pytest

from app.db.base import get_session
from app.db.models.guard import Guard
from app.db.models.skill import Skill
from app.services.generation.skill_resolution import resolve_skill_instructions
from app.services.guardrails.guard_resolution import resolve_enabled_guards

pytestmark = pytest.mark.db

OWNER = "auth0|usage-count-test"


def _db_session():
    return next(get_session())


@pytest.fixture
def skill() -> Skill:
    db = _db_session()
    try:
        s = Skill(
            skill_id=uuid.uuid4(),
            owner_id=OWNER,
            name="Usage count test skill",
            instructions="Be terse.",
            enabled=True,
        )
        db.add(s)
        db.commit()
        db.refresh(s)
        return s
    finally:
        db.close()


@pytest.fixture
def guard() -> Guard:
    db = _db_session()
    try:
        g = Guard(
            guard_id=uuid.uuid4(),
            owner_id=OWNER,
            name="Usage count test guard",
            rule="Be careful.",
            enabled=True,
        )
        db.add(g)
        db.commit()
        db.refresh(g)
        return g
    finally:
        db.close()


def test_resolving_a_skill_increments_its_usage_count(skill: Skill) -> None:
    db = _db_session()
    try:
        resolve_skill_instructions(db, OWNER, [str(skill.skill_id)])
    finally:
        db.close()

    db2 = _db_session()
    try:
        refreshed = db2.get(Skill, skill.skill_id)
        assert refreshed is not None
        assert refreshed.usage_count == 1
    finally:
        db2.close()


def test_resolving_a_guard_increments_its_usage_count(guard: Guard) -> None:
    db = _db_session()
    try:
        resolve_enabled_guards(db, OWNER, [str(guard.guard_id)])
    finally:
        db.close()

    db2 = _db_session()
    try:
        refreshed = db2.get(Guard, guard.guard_id)
        assert refreshed is not None
        assert refreshed.usage_count == 1
    finally:
        db2.close()


def test_resolving_an_unattached_skill_id_does_not_touch_usage_count(skill: Skill) -> None:
    db = _db_session()
    try:
        resolve_skill_instructions(db, OWNER, [str(uuid.uuid4())])  # unrelated id
    finally:
        db.close()

    db2 = _db_session()
    try:
        refreshed = db2.get(Skill, skill.skill_id)
        assert refreshed is not None
        assert refreshed.usage_count == 0
    finally:
        db2.close()
