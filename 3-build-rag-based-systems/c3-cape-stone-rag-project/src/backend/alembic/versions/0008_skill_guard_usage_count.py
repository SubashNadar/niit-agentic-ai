"""skills.usage_count, guards.usage_count

specs/004-graphite-workspace-redesign gap analysis: the reference mockup shows a real
"N uses" counter per Skill/Guard, which this repo had no equivalent for. Incremented at
the point of actual application (skill_resolution.py / guard_resolution.py), not a
click/view counter.

Revision ID: 0008_skill_guard_usage_count
Revises: 0007_query_log_ownership
Create Date: 2026-09-10

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_skill_guard_usage_count"
down_revision: str | None = "0007_query_log_ownership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "skills", sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "guards", sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0")
    )


def downgrade() -> None:
    op.drop_column("guards", "usage_count")
    op.drop_column("skills", "usage_count")
