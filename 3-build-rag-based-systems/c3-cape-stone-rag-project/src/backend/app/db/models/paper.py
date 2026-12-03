"""Metadata schema models — mirror docs/requirements/sample_database_schema.sql
field-for-field for the shared seeded corpus. The additions are `Paper.is_latest_version`
(STRATEGY.md §1's versioning rule) and, per specs/002-user-paper-upload,
`owner_session_id`/`upload_status`/`status_detail`/`expires_at` — all `NULL` for seeded
rows, populated only for session-scoped user uploads (see that spec's data-model.md).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UploadStatus(StrEnum):
    processing = "processing"
    ready = "ready"
    failed = "failed"


class Paper(Base):
    __tablename__ = "papers"

    paper_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text)
    publication_year: Mapped[int | None] = mapped_column(Integer)
    publication_venue: Mapped[str | None] = mapped_column(String(200))
    doi: Mapped[str | None] = mapped_column(String(100), unique=True)
    arxiv_id: Mapped[str | None] = mapped_column(String(50))
    citation_count: Mapped[int] = mapped_column(Integer, default=0)
    pdf_path: Mapped[str | None] = mapped_column(String(500))
    is_latest_version: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # specs/002-user-paper-upload: NULL on all four for the shared seeded corpus.
    owner_session_id: Mapped[str | None] = mapped_column(String(64), index=True)
    upload_status: Mapped[UploadStatus | None] = mapped_column(
        SAEnum(UploadStatus, name="upload_status")
    )
    status_detail: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    paper_authors: Mapped[list["PaperAuthor"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )
    paper_keywords: Mapped[list["PaperKeyword"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )
    chunks: Mapped[list["Chunk"]] = relationship(  # noqa: F821
        back_populates="paper", cascade="all, delete-orphan"
    )


class Author(Base):
    __tablename__ = "authors"

    author_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    affiliation: Mapped[str | None] = mapped_column(String(300))
    email: Mapped[str | None] = mapped_column(String(200))
    orcid: Mapped[str | None] = mapped_column(String(50))
    h_index: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    paper_authors: Mapped[list["PaperAuthor"]] = relationship(
        back_populates="author", cascade="all, delete-orphan"
    )


class PaperAuthor(Base):
    __tablename__ = "paper_authors"
    __table_args__ = (PrimaryKeyConstraint("paper_id", "author_id"),)

    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.paper_id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.author_id", ondelete="CASCADE"))
    author_position: Mapped[int | None] = mapped_column(Integer)
    is_corresponding: Mapped[bool] = mapped_column(Boolean, default=False)

    paper: Mapped["Paper"] = relationship(back_populates="paper_authors")
    author: Mapped["Author"] = relationship(back_populates="paper_authors")


class Keyword(Base):
    __tablename__ = "keywords"

    keyword_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    keyword: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    category: Mapped[str | None] = mapped_column(String(100))

    paper_keywords: Mapped[list["PaperKeyword"]] = relationship(
        back_populates="keyword", cascade="all, delete-orphan"
    )


class PaperKeyword(Base):
    __tablename__ = "paper_keywords"
    __table_args__ = (PrimaryKeyConstraint("paper_id", "keyword_id"),)

    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.paper_id", ondelete="CASCADE"))
    keyword_id: Mapped[int] = mapped_column(
        ForeignKey("keywords.keyword_id", ondelete="CASCADE")
    )

    paper: Mapped["Paper"] = relationship(back_populates="paper_keywords")
    keyword: Mapped["Keyword"] = relationship(back_populates="paper_keywords")


class Citation(Base):
    __tablename__ = "citations"
    __table_args__ = (PrimaryKeyConstraint("citing_paper_id", "cited_paper_id"),)

    citing_paper_id: Mapped[int] = mapped_column(
        ForeignKey("papers.paper_id", ondelete="CASCADE")
    )
    cited_paper_id: Mapped[int] = mapped_column(
        ForeignKey("papers.paper_id", ondelete="CASCADE")
    )
    citation_context: Mapped[str | None] = mapped_column(Text)

    citing_paper: Mapped["Paper"] = relationship(foreign_keys=[citing_paper_id])
    cited_paper: Mapped["Paper"] = relationship(foreign_keys=[cited_paper_id])
