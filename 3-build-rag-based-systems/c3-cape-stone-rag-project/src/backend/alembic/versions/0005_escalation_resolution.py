"""escalation resolution fields

STRATEGY.md §7: "Reviewer edits/approves the answer; the corrected answer is stored
back as a verified QA pair." Two nullable Text columns on `escalations` capturing that
reviewer output — NULL for every pre-existing row, including ones already resolved
before this migration.

Revision ID: 0005_escalation_resolution
Revises: 0004_paper_upload_scoping
Create Date: 2026-09-04

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_escalation_resolution"
down_revision: str | None = "0004_paper_upload_scoping"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("escalations", sa.Column("resolution_answer", sa.Text()))
    op.add_column("escalations", sa.Column("resolution_notes", sa.Text()))


def downgrade() -> None:
    op.drop_column("escalations", "resolution_notes")
    op.drop_column("escalations", "resolution_answer")
