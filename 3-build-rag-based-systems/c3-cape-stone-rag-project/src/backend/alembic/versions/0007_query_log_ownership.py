"""query_logs.owner_id

specs/004-graphite-workspace-redesign: nullable owner attribution for query_logs, plus
this migration is the point where query.py/stream_query.py start actually writing rows
to a table that existed but was never populated before this feature (research.md #5).

Revision ID: 0007_query_log_ownership
Revises: 0006_skills_guards
Create Date: 2026-09-09

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_query_log_ownership"
down_revision: str | None = "0006_skills_guards"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("query_logs", sa.Column("owner_id", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("query_logs", "owner_id")
