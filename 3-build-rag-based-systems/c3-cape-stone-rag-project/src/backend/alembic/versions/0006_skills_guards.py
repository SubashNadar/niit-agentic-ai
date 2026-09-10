"""skills and guards tables

specs/004-graphite-workspace-redesign: Skill (user-authored reusable generation
instructions) and Guard (user-authored content rules, evaluated alongside the fixed
pipeline guardrails). Both are owned by an Auth0 subject id (constitution Principle IX)
rather than the browser-session id uploads use, since they must outlive a session.

Revision ID: 0006_skills_guards
Revises: 0005_escalation_resolution
Create Date: 2026-09-09

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_skills_guards"
down_revision: str | None = "0005_escalation_resolution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

guard_behavior = postgresql.ENUM("refuse", "warn", name="guard_behavior", create_type=False)


def upgrade() -> None:
    op.create_table(
        "skills",
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_skills_owner_id", "skills", ["owner_id"])

    guard_behavior.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "guards",
        sa.Column("guard_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("rule", sa.Text(), nullable=False),
        sa.Column("behavior", guard_behavior, nullable=False, server_default="refuse"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_guards_owner_id", "guards", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_guards_owner_id", table_name="guards")
    op.drop_table("guards")
    guard_behavior.drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_skills_owner_id", table_name="skills")
    op.drop_table("skills")
