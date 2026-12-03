"""pgvector extension + chunks table + HNSW/GIN indexes

STRATEGY.md §3: dense (pgvector HNSW cosine) + sparse (Postgres full-text tsvector/GIN)
hybrid retrieval. Embedding dimension is 1536 (OpenAI text-embedding-3-small) for MVP —
see app/db/models/chunk.py's module docstring for the documented Phase-2 SPECTER2
(768-dim) migration cost this locks in.

Revision ID: 0002_pgvector_chunks
Revises: 0001_initial_schema
Create Date: 2026-08-28

"""
from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID

from alembic import op

revision: str = "0002_pgvector_chunks"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMBEDDING_DIM = 1536


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # create_type=False on both: create the Postgres ENUM types explicitly below, once,
    # rather than letting op.create_table() also try to create them — with the default
    # create_type=True, SQLAlchemy attempts to CREATE TYPE a second time when the table
    # itself is created and raises DuplicateObject since checkfirst isn't applied there.
    # Must use the postgresql-dialect ENUM (not the generic sa.Enum) for create_type to
    # actually take effect on the instance used by the table-creation DDL visitor.
    node_type = PGEnum(
        "ABSTRACT", "TEXT", "TABLE", "FIGURE", name="node_type", create_type=False
    )
    section_type = PGEnum(
        "abstract", "intro", "method", "result", "discussion", "conclusion",
        name="section_type", create_type=False,
    )
    node_type.create(op.get_bind(), checkfirst=True)
    section_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "chunks",
        sa.Column("chunk_id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "paper_id", sa.Integer(), sa.ForeignKey("papers.paper_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("node_type", node_type, nullable=False),
        sa.Column(
            "parent_chunk_id", UUID(as_uuid=True),
            sa.ForeignKey("chunks.chunk_id", ondelete="SET NULL"),
        ),
        sa.Column("section_title", sa.String(300)),
        sa.Column("section_type", section_type),
        sa.Column("page_start", sa.Integer()),
        sa.Column("page_end", sa.Integer()),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("cited_ref_ids", JSONB(), server_default="[]"),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column(
            "content_tsv",
            TSVECTOR(),
            sa.Computed("to_tsvector('english', content)", persisted=True),
        ),
        sa.Column("is_latest_version", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.execute(
        "CREATE INDEX ix_chunks_embedding_hnsw ON chunks "
        "USING hnsw (embedding vector_cosine_ops);"
    )
    op.execute("CREATE INDEX ix_chunks_content_tsv_gin ON chunks USING gin (content_tsv);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_content_tsv_gin;")
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw;")
    op.drop_table("chunks")
    sa.Enum(name="section_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="node_type").drop(op.get_bind(), checkfirst=True)
