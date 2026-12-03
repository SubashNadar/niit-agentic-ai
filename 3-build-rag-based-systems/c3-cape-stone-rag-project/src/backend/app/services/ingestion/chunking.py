"""Real for specs/002-user-paper-upload: flat paragraph-window chunking over the
per-page text/tables `pdf_fallback.py` extracts (`chunk_document`) — used whenever GROBID
is unconfigured or fails to parse a given upload — plus `chunk_grobid_document`, which
windows the same way but over GROBID's real section tree (`grobid_client.py`) so each
chunk carries a genuine `section_title`/`section_type` instead of none. Both are flat
`TEXT`/`TABLE`/`ABSTRACT` rows with `parent_chunk_id` left null — the same pattern
`scripts/seed_dev_data.py` already uses for `ABSTRACT` chunks; neither path builds
STRATEGY §2's hierarchical parent/child structure.

Word count is used as a cheap proxy for the "300-500 token" target in STRATEGY.md §2 —
close enough for a paragraph-window sizing heuristic without adding a tokenizer
dependency.
"""

import re

from app.db.models.chunk import Chunk, NodeType, SectionType

_MIN_WORDS = 300
_MAX_WORDS = 500
_OVERLAP_RATIO = 0.15

_SECTION_TYPE_KEYWORDS: tuple[tuple[SectionType, tuple[str, ...]], ...] = (
    (SectionType.intro, ("introduction",)),
    (SectionType.method, ("method", "approach", "methodology")),
    (SectionType.result, ("result", "evaluation", "experiment")),
    (SectionType.discussion, ("discussion",)),
    (SectionType.conclusion, ("conclusion",)),
)


def _flatten_paragraphs(pages: list[dict]) -> list[tuple[str, int]]:
    """`pages` is `pdf_fallback.extract_text_and_images()["pages"]`. Splits each page's
    text on blank lines (paragraph boundaries); a page with no text (e.g. scanned)
    simply contributes nothing.
    """
    flat: list[tuple[str, int]] = []
    for page in pages:
        for paragraph in re.split(r"\n\s*\n", page["text"]):
            paragraph = paragraph.strip()
            if paragraph:
                flat.append((paragraph, page["page_number"]))
    return flat


def _paragraph_windows(paragraphs: list[tuple[str, int | None]]) -> list[dict]:
    """Greedy windows targeting ~_MIN_WORDS-_MAX_WORDS words each. A paragraph is the
    smallest unit ever moved between windows — never split mid-sentence, per STRATEGY
    §2's rule. Consecutive windows overlap by carrying the previous window's last
    paragraph forward as the next window's first, a coarse paragraph-granularity stand-in
    for the ~15% word overlap STRATEGY §2 specifies.
    """
    windows: list[dict] = []
    group: list[tuple[str, int]] = []
    idx = 0
    while idx < len(paragraphs):
        group.append(paragraphs[idx])
        idx += 1
        word_count = sum(len(p.split()) for p, _ in group)
        is_last = idx >= len(paragraphs)
        if word_count >= _MIN_WORDS or word_count >= _MAX_WORDS or is_last:
            windows.append(
                {
                    "text": " ".join(p for p, _ in group),
                    "page_start": group[0][1],
                    "page_end": group[-1][1],
                }
            )
            if is_last:
                break
            group = group[-1:] if len(group) > 1 else []
    return windows


def _paragraphs_from_text(text: str) -> list[tuple[str, None]]:
    """Same paragraph splitting as `_flatten_paragraphs`, but for GROBID section text
    that has no per-paragraph page number to carry — `_paragraph_windows` treats the
    second tuple element as an opaque page marker, so `None` flows through untouched
    and `Chunk.page_start`/`page_end` end up null (both columns are nullable).
    """
    return [(p.strip(), None) for p in re.split(r"\n\s*\n", text) if p.strip()]


def _infer_section_type(title: str | None) -> SectionType | None:
    if not title:
        return None
    lowered = title.lower()
    for section_type, keywords in _SECTION_TYPE_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return section_type
    return None


def _serialize_table(rows: list[list[str | None]]) -> str:
    """A pdfplumber table's rows as tab-separated text — keeps cell values as plain
    text so both embeddings and full-text search see them, without a structured table
    format neither of those two retrieval paths would parse anyway.
    """
    return "\n".join("\t".join(cell or "" for cell in row) for row in rows)


def chunk_tables(tables: list[dict]) -> list[Chunk]:
    """Build `TABLE` chunks from `tables` (pdf_fallback.extract_tables()). Shared by
    both `chunk_document` and the GROBID path in `upload_pipeline.py` — table extraction
    is always pdfplumber's job regardless of which parser produced the surrounding text
    (STRATEGY.md §1: GROBID doesn't extract raster/table data at all).
    """
    chunks: list[Chunk] = []
    for table in tables:
        content = _serialize_table(table["rows"])
        if not content.strip():
            continue
        chunks.append(
            Chunk(
                node_type=NodeType.TABLE,
                content=content,
                page_start=table["page_number"],
                page_end=table["page_number"],
            )
        )
    return chunks


def chunk_document(pages: list[dict], tables: list[dict]) -> list[Chunk]:
    """Build flat `TEXT` chunks from `pages` (pdf_fallback.extract_text_and_images())
    and `TABLE` chunks from `tables` (pdf_fallback.extract_tables()). Returned `Chunk`
    objects have no `paper_id` or `embedding` set — the caller (upload_pipeline.py)
    assigns both before persisting.
    """
    chunks: list[Chunk] = [
        Chunk(
            node_type=NodeType.TEXT,
            content=window["text"],
            page_start=window["page_start"],
            page_end=window["page_end"],
        )
        for window in _paragraph_windows(_flatten_paragraphs(pages))
    ]
    chunks.extend(chunk_tables(tables))
    return chunks


def chunk_grobid_document(document: dict) -> list[Chunk]:
    """Build chunks from a GROBID unified document schema
    (`grobid_client.parse_pdf_via_grobid`): one `ABSTRACT` chunk when GROBID found an
    abstract, then paragraph-windowed `TEXT` chunks per structural section, each carrying
    that section's real `section_title`/inferred `section_type` — the fallback
    `chunk_document` path has no section tree to draw either from. Table chunks are not
    built here; the caller combines this with `chunk_tables()` (pdfplumber's job either
    way). Returned `Chunk` objects have no `paper_id` or `embedding` set, same contract
    as `chunk_document`.
    """
    chunks: list[Chunk] = []

    abstract = (document.get("abstract") or "").strip()
    if abstract:
        chunks.append(
            Chunk(
                node_type=NodeType.ABSTRACT,
                content=abstract,
                section_title="Abstract",
                section_type=SectionType.abstract,
            )
        )

    for section in document.get("sections", []):
        content = (section.get("content") or "").strip()
        if not content:
            continue
        title = section.get("title")
        section_type = _infer_section_type(title)
        for window in _paragraph_windows(_paragraphs_from_text(content)):
            chunks.append(
                Chunk(
                    node_type=NodeType.TEXT,
                    content=window["text"],
                    section_title=title,
                    section_type=section_type,
                )
            )

    return chunks
