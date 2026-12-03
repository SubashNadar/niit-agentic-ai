"""GET /api/v1/papers and GET /api/v1/papers/{paper_id} — real routes (not stubs) over
the seeded metadata schema, filterable by year/venue/author/keyword.

specs/002-user-paper-upload: both routes are scoped to the shared corpus
(`owner_session_id IS NULL`) — a session-scoped upload is never listed here regardless
of whose session is asking, since it has no curated bibliographic metadata (authors,
keywords, citation graph) to browse and is reached through GET /api/v1/uploads instead.
Without this filter, every uploaded paper would leak into the public papers list for
every visitor, which is a stronger violation than "just" leaking to another session.

GET /{paper_id} additionally attaches `external_metadata` — a live Semantic Scholar
lookup via app/services/integrations/mcp_client.py — when `MCP_SERVER_URL` is
configured; omitted (not null-filled) when unconfigured or the lookup fails, since it's
optional enrichment on top of the local corpus data, never a dependency of it.
"""

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.db.models.paper import Author, Citation, Keyword, Paper, PaperAuthor, PaperKeyword
from app.dependencies import AppSettings, DbSession
from app.schemas.paper import (
    AuthorOut,
    ExternalMetadataOut,
    PaperDetail,
    PaperListItem,
    PaperListResponse,
    RelatedPaperOut,
)
from app.services.integrations.mcp_client import fetch_external_paper_metadata

router = APIRouter(prefix="/api/v1/papers", tags=["papers"])


def _to_list_item(paper: Paper) -> PaperListItem:
    return PaperListItem(
        paper_id=paper.paper_id,
        title=paper.title,
        abstract=paper.abstract,
        publication_year=paper.publication_year,
        publication_venue=paper.publication_venue,
        doi=paper.doi,
        arxiv_id=paper.arxiv_id,
        citation_count=paper.citation_count,
        authors=[
            AuthorOut(name=pa.author.name, affiliation=pa.author.affiliation)
            for pa in sorted(paper.paper_authors, key=lambda pa: pa.author_position or 0)
        ],
        keywords=[pk.keyword.keyword for pk in paper.paper_keywords],
    )


@router.get("", response_model=PaperListResponse)
def list_papers(
    db: DbSession,
    year: int | None = None,
    venue: str | None = None,
    author: str | None = None,
    keyword: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaperListResponse:
    stmt = (
        select(Paper)
        .where(Paper.is_latest_version.is_(True), Paper.owner_session_id.is_(None))
        .options(
            selectinload(Paper.paper_authors).selectinload(PaperAuthor.author),
            selectinload(Paper.paper_keywords).selectinload(PaperKeyword.keyword),
        )
    )
    if year is not None:
        stmt = stmt.where(Paper.publication_year == year)
    if venue is not None:
        stmt = stmt.where(func.lower(Paper.publication_venue).contains(venue.lower()))
    if author is not None:
        stmt = stmt.join(PaperAuthor, PaperAuthor.paper_id == Paper.paper_id).join(
            Author, Author.author_id == PaperAuthor.author_id
        ).where(func.lower(Author.name).contains(author.lower()))
    if keyword is not None:
        stmt = stmt.join(PaperKeyword, PaperKeyword.paper_id == Paper.paper_id).join(
            Keyword, Keyword.keyword_id == PaperKeyword.keyword_id
        ).where(func.lower(Keyword.keyword) == keyword.lower())
    stmt = stmt.distinct().order_by(Paper.paper_id)

    all_matching = list(db.execute(stmt).unique().scalars().all())
    total = len(all_matching)
    start = (page - 1) * page_size
    page_items = all_matching[start : start + page_size]

    return PaperListResponse(
        items=[_to_list_item(p) for p in page_items], total=total, page=page, page_size=page_size
    )


@router.get("/{paper_id}", response_model=PaperDetail)
def get_paper(db: DbSession, settings: AppSettings, paper_id: int) -> PaperDetail:
    stmt = (
        select(Paper)
        .where(Paper.paper_id == paper_id, Paper.owner_session_id.is_(None))
        .options(
            selectinload(Paper.paper_authors).selectinload(PaperAuthor.author),
            selectinload(Paper.paper_keywords).selectinload(PaperKeyword.keyword),
        )
    )
    paper = db.execute(stmt).unique().scalar_one_or_none()
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found")

    citing_rows = db.execute(
        select(Paper.paper_id, Paper.title)
        .join(Citation, Citation.citing_paper_id == Paper.paper_id)
        .where(Citation.cited_paper_id == paper_id)
    ).all()
    cited_rows = db.execute(
        select(Paper.paper_id, Paper.title)
        .join(Citation, Citation.cited_paper_id == Paper.paper_id)
        .where(Citation.citing_paper_id == paper_id)
    ).all()

    external = fetch_external_paper_metadata(paper, settings)

    base = _to_list_item(paper)
    return PaperDetail(
        **base.model_dump(),
        citing_papers=[RelatedPaperOut(paper_id=r[0], title=r[1]) for r in citing_rows],
        cited_papers=[RelatedPaperOut(paper_id=r[0], title=r[1]) for r in cited_rows],
        external_metadata=ExternalMetadataOut(**external) if external else None,
    )
