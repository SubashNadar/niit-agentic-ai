"""paper upload scoping

specs/002-user-paper-upload data-model.md: four nullable columns on `papers` so a
session-scoped user upload is just a Paper row with these set, instead of a new table.
NULL on all four for the existing shared seeded corpus — no behavior change for it.

Revision ID: 0004_paper_upload_scoping
Revises: 0003_query_logs_escalations
Create Date: 2026-09-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM as PGEnum

from alembic import op

revision: str = "0004_paper_upload_scoping"
down_revision: str | None = "0003_query_logs_escalations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    upload_status = PGEnum(
        "processing", "ready", "failed", name="upload_status", create_type=False
    )
    upload_status.create(op.get_bind(), checkfirst=True)

    op.add_column("papers", sa.Column("owner_session_id", sa.String(length=64)))
    op.add_column("papers", sa.Column("upload_status", upload_status))
    op.add_column("papers", sa.Column("status_detail", sa.Text()))
    op.add_column("papers", sa.Column("expires_at", sa.DateTime()))
    op.create_index("ix_papers_owner_session_id", "papers", ["owner_session_id"])
    op.create_index("ix_papers_expires_at", "papers", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_papers_expires_at", table_name="papers")
    op.drop_index("ix_papers_owner_session_id", table_name="papers")
    op.drop_column("papers", "expires_at")
    op.drop_column("papers", "status_detail")
    op.drop_column("papers", "upload_status")
    op.drop_column("papers", "owner_session_id")
    sa.Enum(name="upload_status").drop(op.get_bind(), checkfirst=True)
