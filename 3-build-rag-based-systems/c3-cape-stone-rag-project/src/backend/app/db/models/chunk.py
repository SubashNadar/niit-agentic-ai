"""The Chunk table: the retrievable unit for hybrid (dense + sparse) search.

MVP only ever inserts `node_type=ABSTRACT` rows (one per seeded paper, via
scripts/seed_dev_data.py). TEXT/TABLE/FIGURE rows and the hierarchical
`parent_chunk_id` parent/child structure are the Phase-2 ingestion path
(app/services/ingestion/) — the column exists now so the schema doesn't need a
migration when that lands, but nothing populates it yet.

Embedding dimension is 1536 (OpenAI text-embedding-3-small) for MVP. Phase-2 SPECTER2
embeddings are 768-dim — switching requires a new migration + full re-embed, not a
config flag; documented here and in specs/001-researchhub-mvp/data-model.md so it isn't
a surprise later.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Computed,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

EMBEDDING_DIM = 1536


class NodeType(StrEnum):
    ABSTRACT = "ABSTRACT"
    TEXT = "TEXT"
    TABLE = "TABLE"
    FIGURE = "FIGURE"


class SectionType(StrEnum):
    abstract = "abstract"
    intro = "intro"
    method = "method"
    result = "result"
    discussion = "discussion"
    conclusion = "conclusion"


class Chunk(Base):
    __tablename__ = "chunks"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    paper_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("papers.paper_id", ondelete="CASCADE"), nullable=False
    )
    node_type: Mapped[NodeType] = mapped_column(
        SAEnum(NodeType, name="node_type"), nullable=False
    )
    parent_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chunks.chunk_id", ondelete="SET NULL")
    )
    section_title: Mapped[str | None] = mapped_column(String(300))
    section_type: Mapped[SectionType | None] = mapped_column(
        SAEnum(SectionType, name="section_type")
    )
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    cited_ref_ids: Mapped[list] = mapped_column(JSONB, default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', content)", persisted=True)
    )
    is_latest_version: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    paper: Mapped["Paper"] = relationship(back_populates="chunks")  # noqa: F821
    parent_chunk: Mapped["Chunk | None"] = relationship(remote_side=[chunk_id])
