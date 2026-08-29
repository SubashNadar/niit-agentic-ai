"""initial schema — mirrors docs/requirements/sample_database_schema.sql field-for-field

Only addition vs. the sample SQL: `papers.is_latest_version` (STRATEGY.md §1 versioning).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-28

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "papers",
        sa.Column("paper_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("abstract", sa.Text()),
        sa.Column("publication_year", sa.Integer()),
        sa.Column("publication_venue", sa.String(200)),
        sa.Column("doi", sa.String(100), unique=True),
        sa.Column("arxiv_id", sa.String(50)),
        sa.Column("citation_count", sa.Integer(), server_default="0"),
        sa.Column("pdf_path", sa.String(500)),
        sa.Column("is_latest_version", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "authors",
        sa.Column("author_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("affiliation", sa.String(300)),
        sa.Column("email", sa.String(200)),
        sa.Column("orcid", sa.String(50)),
        sa.Column("h_index", sa.Integer()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "paper_authors",
        sa.Column(
            "paper_id", sa.Integer(), sa.ForeignKey("papers.paper_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "author_id", sa.Integer(), sa.ForeignKey("authors.author_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("author_position", sa.Integer()),
        sa.Column("is_corresponding", sa.Boolean(), server_default=sa.false()),
    )

    op.create_table(
        "keywords",
        sa.Column("keyword_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("keyword", sa.String(100), nullable=False, unique=True),
        sa.Column("category", sa.String(100)),
    )

    op.create_table(
        "paper_keywords",
        sa.Column(
            "paper_id", sa.Integer(), sa.ForeignKey("papers.paper_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "keyword_id", sa.Integer(), sa.ForeignKey("keywords.keyword_id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "citations",
        sa.Column(
            "citing_paper_id", sa.Integer(), sa.ForeignKey("papers.paper_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "cited_paper_id", sa.Integer(), sa.ForeignKey("papers.paper_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("citation_context", sa.Text()),
    )


def downgrade() -> None:
    op.drop_table("citations")
    op.drop_table("paper_keywords")
    op.drop_table("keywords")
    op.drop_table("paper_authors")
    op.drop_table("authors")
    op.drop_table("papers")
