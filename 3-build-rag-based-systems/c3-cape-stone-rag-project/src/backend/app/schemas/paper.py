"""Pydantic response schemas for GET /api/v1/papers[/{paper_id}]."""

from pydantic import BaseModel, ConfigDict


class AuthorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    affiliation: str | None = None


class PaperListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    paper_id: int
    title: str
    abstract: str | None = None
    publication_year: int | None = None
    publication_venue: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    citation_count: int
    authors: list[AuthorOut] = []
    keywords: list[str] = []


class PaperListResponse(BaseModel):
    items: list[PaperListItem]
    total: int
    page: int
    page_size: int


class RelatedPaperOut(BaseModel):
    paper_id: int
    title: str


class PaperDetail(PaperListItem):
    citing_papers: list[RelatedPaperOut] = []
    cited_papers: list[RelatedPaperOut] = []
