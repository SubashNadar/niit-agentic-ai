"""Real for specs/002-user-paper-upload: flat paragraph-window chunking over the
per-page text/tables `pdf_fallback.py` extracts, replacing the original hierarchical
GROBID-section-based stub this module documented.

Per that spec's research.md item 2, uploads use a deliberately simpler chunking path
than STRATEGY.md §2's full design: no GROBID section tree exists for an uploaded PDF (no
GROBID involved at all — see pdf_fallback.py), so there's nothing to build a hierarchical
parent/child structure *from*. Chunks here are flat `TEXT`/`TABLE` rows with
`parent_chunk_id` left null — the same pattern `scripts/seed_dev_data.py` already uses
for `ABSTRACT` chunks. This is why `chunk_document()`'s signature no longer matches
STRATEGY §1's "unified document schema" the original stub expected: that shape doesn't
exist on this path.

Word count is used as a cheap proxy for the "300-500 token" target in STRATEGY.md §2 —
close enough for a paragraph-window sizing heuristic without adding a tokenizer
dependency.
"""

import re

from app.db.models.chunk import Chunk, NodeType

_MIN_WORDS = 300
_MAX_WORDS = 500
_OVERLAP_RATIO = 0.15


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


def _paragraph_windows(paragraphs: list[tuple[str, int]]) -> list[dict]:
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


def _serialize_table(rows: list[list[str | None]]) -> str:
    """A pdfplumber table's rows as tab-separated text — keeps cell values as plain
    text so both embeddings and full-text search see them, without a structured table
    format neither of those two retrieval paths would parse anyway.
    """
    return "\n".join("\t".join(cell or "" for cell in row) for row in rows)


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
