"""SQL-side retrieval: STRATEGY.md §4 Stage 3 candidate-paper-set generation for the
HYBRID flow, the sparse (full-text) half of hybrid chunk retrieval, and a small
rule-based resolver for the SQL route's direct metadata answers.

The SQL-route resolver is deliberately a set of deterministic pattern matches over the
seeded schema's common question shapes (the same ones documented as sample queries in
docs/requirements/sample_database_schema.sql: count by year, authors of a paper, venue
of a paper, citation count, papers by author) rather than an LLM-driven text-to-SQL
engine — accurate and hallucination-free for the MVP's fixed metadata schema, which is
exactly what the SQL route promises.
"""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.chunk import Chunk
from app.db.models.paper import Author, Citation, Keyword, Paper, PaperAuthor, PaperKeyword

_TITLE_STOPWORDS = {"the", "paper", "a", "an"}


def _find_paper_by_fuzzy_title(
    db: Session, fragment: str, owner_session_id: str | None
) -> Paper | None:
    """Best-effort title match: case-insensitive substring, either direction. Scoped
    (Constitution Principle VI) — an unscoped scan here would let one session discover
    another session's uploaded paper by title guess, even without matching any other
    field.
    """
    fragment = fragment.strip().strip("?.,'\"")
    if not fragment:
        return None
    papers = db.execute(_session_scope_papers(select(Paper), owner_session_id)).scalars().all()
    fragment_lower = fragment.lower()
    for paper in papers:
        if fragment_lower in paper.title.lower() or paper.title.lower() in fragment_lower:
            return paper
    # Loose token-overlap fallback for partial titles like "FlashAttention paper".
    frag_tokens = {t for t in re.findall(r"[a-z0-9]+", fragment_lower) if t not in _TITLE_STOPWORDS}
    best, best_overlap = None, 0
    for paper in papers:
        title_tokens = set(re.findall(r"[a-z0-9]+", paper.title.lower()))
        overlap = len(frag_tokens & title_tokens)
        if overlap > best_overlap:
            best, best_overlap = paper, overlap
    return best if best_overlap > 0 else None


def _session_scope_papers(stmt, owner_session_id: str | None):
    """specs/002-user-paper-upload, Constitution Principle VI — see the identical
    filter in vector_retriever.py's `_session_scope`. Applied directly to `Paper` here
    since this query doesn't go through `Chunk`.
    """
    return stmt.where(
        (Paper.owner_session_id.is_(None)) | (Paper.owner_session_id == owner_session_id),
        (Paper.expires_at.is_(None)) | (Paper.expires_at > func.now()),
    )


def candidate_paper_ids(
    db: Session,
    years: list[int],
    authors: list[str],
    topics: list[str],
    owner_session_id: str | None,
) -> list[int]:
    """STRATEGY.md §4 Stage 3 step 1: run the SQL sub-query to get a candidate
    paper-ID set before vector search is constrained to it. Any combination of filters
    is AND-ed; no filters means "all papers" (HYBRID/RAG then search the whole corpus) —
    scoped to the requesting session, never another session's uploads.
    """
    stmt = select(Paper.paper_id).where(Paper.is_latest_version.is_(True))
    stmt = _session_scope_papers(stmt, owner_session_id)
    if years:
        stmt = stmt.where(Paper.publication_year.in_(years))
    if authors:
        stmt = stmt.join(PaperAuthor).join(Author).where(
            func.lower(Author.name).in_([a.lower() for a in authors])
        )
    if topics:
        stmt = (
            stmt.join(PaperKeyword, PaperKeyword.paper_id == Paper.paper_id)
            .join(Keyword, Keyword.keyword_id == PaperKeyword.keyword_id)
            .where(func.lower(Keyword.keyword).in_([t.lower() for t in topics]))
        )
    return list(db.execute(stmt.distinct()).scalars().all())


def keyword_search_chunks(
    db: Session,
    query_text: str,
    owner_session_id: str | None,
    paper_ids: list[int] | None = None,
    limit: int = 30,
) -> list[tuple[Chunk, float]]:
    """Sparse half of hybrid retrieval: Postgres full-text search via `ts_rank` against
    the generated `content_tsv` column (STRATEGY.md §3 — critical for exact matches on
    model/dataset names that dense embeddings frequently miss).
    """
    tsquery = func.plainto_tsquery("english", query_text)
    rank = func.ts_rank(Chunk.content_tsv, tsquery)
    stmt = (
        select(Chunk, rank.label("rank"))
        .join(Paper, Paper.paper_id == Chunk.paper_id)
        .where(Chunk.content_tsv.op("@@")(tsquery))
        .where(Chunk.is_latest_version.is_(True))
    )
    stmt = _session_scope_papers(stmt, owner_session_id)
    if paper_ids is not None:
        stmt = stmt.where(Chunk.paper_id.in_(paper_ids))
    stmt = stmt.order_by(rank.desc()).limit(limit)
    return [(row[0], float(row[1])) for row in db.execute(stmt).all()]


def resolve_sql_answer(
    db: Session, query: str, years: list[int], owner_session_id: str | None
) -> tuple[str, list[Paper]]:
    """Rule-based resolver for the pure-SQL route. Returns (answer_text, source_papers).
    Every Paper query here is scoped (Constitution Principle VI) — even an aggregate
    count must never reflect another session's uploads, and a fuzzy title match must
    never surface another session's paper's existence.
    """
    q = query.strip().lower()

    # "how many papers cite <title>" — checked before the more general "how many
    # papers" substring match below, which would otherwise shadow this branch: that
    # check is an unanchored substring test, and "how many papers cite X" contains
    # "how many papers" too, so it must lose to this more specific pattern.
    m = re.search(r"how many papers cite\s+(.+)", q)
    if m:
        paper = _find_paper_by_fuzzy_title(db, m.group(1), owner_session_id)
        if paper is None:
            return "No paper in the corpus matches that title.", []
        count = db.execute(
            select(func.count())
            .select_from(Citation)
            .where(Citation.cited_paper_id == paper.paper_id)
        ).scalar_one()
        return f"{count} papers in the corpus cite '{paper.title}'.", [paper]

    # "how many papers [were published in|in] <year>?"
    if "how many papers" in q:
        stmt = _session_scope_papers(
            select(Paper).where(Paper.is_latest_version.is_(True)), owner_session_id
        )
        if years:
            stmt = stmt.where(Paper.publication_year.in_(years))
        papers = list(db.execute(stmt).scalars().all())
        year_clause = f" in {years[0]}" if years else ""
        return f"There are {len(papers)} papers{year_clause} in the corpus.", papers

    # "list all authors of <title>" / "who wrote/authored <title>"
    m = re.search(r"(?:authors? of|who (?:wrote|authored))\s+(.+)", q)
    if m:
        paper = _find_paper_by_fuzzy_title(db, m.group(1), owner_session_id)
        if paper is None:
            return "No paper in the corpus matches that title.", []
        authors = [
            pa.author.name
            for pa in sorted(paper.paper_authors, key=lambda pa: pa.author_position or 0)
        ]
        return f"The authors of '{paper.title}' are: {', '.join(authors)}.", [paper]

    # "what venue was <title> published in"
    m = re.search(r"what venue was\s+(.+?)\s+published", q)
    if m:
        paper = _find_paper_by_fuzzy_title(db, m.group(1), owner_session_id)
        if paper is None:
            return "No paper in the corpus matches that title.", []
        return f"'{paper.title}' was published in {paper.publication_venue}.", [paper]

    # "what year was <title> published"
    m = re.search(r"what year was\s+(.+?)\s+published", q)
    if m:
        paper = _find_paper_by_fuzzy_title(db, m.group(1), owner_session_id)
        if paper is None:
            return "No paper in the corpus matches that title.", []
        return f"'{paper.title}' was published in {paper.publication_year}.", [paper]

    # "citation count for <title>" / "how many citations does <title> have"
    m = re.search(r"citation count for\s+(.+)", q) or re.search(
        r"how many citations?\s+(?:does\s+)?(.+?)\s+have", q
    )
    if m:
        paper = _find_paper_by_fuzzy_title(db, m.group(1), owner_session_id)
        if paper is None:
            return "No paper in the corpus matches that title.", []
        return f"'{paper.title}' has {paper.citation_count} citations.", [paper]

    # "list papers by <author>" / "papers by <author>"
    m = re.search(r"papers? by\s+(.+)", q)
    if m:
        name_fragment = m.group(1).strip().strip("?.,'\"")
        stmt = _session_scope_papers(
            select(Paper)
            .join(PaperAuthor)
            .join(Author)
            .where(func.lower(Author.name).like(f"%{name_fragment.lower()}%")),
            owner_session_id,
        )
        papers = list(db.execute(stmt.distinct()).scalars().all())
        if not papers:
            return f"No papers found by an author matching '{name_fragment}'.", []
        titles = "; ".join(p.title for p in papers)
        return f"Papers by an author matching '{name_fragment}': {titles}.", papers

    # Fallback: no specific pattern matched — return the count filtered by any parsed
    # year, which is the most common single SQL intent and a safe default.
    stmt = _session_scope_papers(
        select(Paper).where(Paper.is_latest_version.is_(True)), owner_session_id
    )
    if years:
        stmt = stmt.where(Paper.publication_year.in_(years))
    papers = list(db.execute(stmt).scalars().all())
    return (
        f"Found {len(papers)} matching papers in the metadata corpus "
        "(no more specific SQL pattern matched this question).",
        papers,
    )
