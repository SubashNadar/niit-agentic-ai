"""Upload ingestion for specs/002-user-paper-upload: parse -> chunk -> embed ->
persist -> flip `Paper.upload_status`.

Execution is selected by `app/services/ingestion/queue.py`: FastAPI BackgroundTasks for
the local MVP path, inline for deterministic checks, and later a durable queue backend.

Per STRATEGY.md §1's parser pipeline order: GROBID (`grobid_client.py`) is tried first
when `settings.has_grobid`, producing real section-tagged `TEXT`/`ABSTRACT` chunks plus
title/authors/venue/year metadata; any GROBID failure (unconfigured, unreachable, or a
document it can't usefully parse) falls back to the existing flat PyMuPDF/pdfplumber
path unconditionally — this mirrors `reranker.rerank_chunks`'s model-then-offline-fallback
shape. Table extraction (pdfplumber) always runs independently of which text path was
used, since GROBID doesn't extract table data either way.
"""

import logging
import os
import xml.etree.ElementTree as ET

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.base import SessionLocal
from app.db.models.paper import Author, Paper, PaperAuthor, UploadStatus
from app.services.ingestion.chunking import chunk_document, chunk_grobid_document, chunk_tables
from app.services.ingestion.grobid_client import parse_pdf_via_grobid
from app.services.ingestion.pdf_fallback import extract_tables, extract_text_and_images
from app.services.retrieval.embeddings import embed_text

logger = logging.getLogger(__name__)


def process_upload(paper_id: int, pdf_path: str, settings: Settings) -> None:
    """Runs after the `202 UploadAccepted` response has already been sent — opens its
    own DB session rather than reusing the request's (which may already be closed by
    the time a `BackgroundTask` runs). Every failure mode here ends in
    `upload_status="failed"` with a specific `status_detail` (FR-005) — never left
    silently stuck at `"processing"`.
    """
    db = SessionLocal()
    paper: Paper | None = None
    try:
        paper = db.get(Paper, paper_id)
        if paper is None:
            logger.warning("process_upload: paper %s no longer exists, skipping", paper_id)
            return

        grobid_document = _parse_via_grobid(paper_id, pdf_path, settings)
        chunks = chunk_grobid_document(grobid_document) if grobid_document else []

        if chunks:
            _apply_grobid_metadata(db, paper, grobid_document)
        else:
            try:
                parsed = extract_text_and_images(pdf_path)
            except Exception:  # noqa: BLE001 - fitz raising means an unreadable/corrupt file
                logger.info("Upload %s: unreadable PDF", paper_id, exc_info=True)
                _fail(db, paper, "This file couldn't be opened as a PDF.")
                return

            pages = parsed["pages"]
            if not any(p["text"] for p in pages):
                _fail(db, paper, "No extractable text layer found (scanned image PDF).")
                return

            chunks = chunk_document(pages, tables=[])
            extracted_title = _extract_title_from_text(pages[0]["text"])
            if extracted_title:
                paper.title = extracted_title

        try:
            tables = extract_tables(pdf_path)
        except Exception:  # noqa: BLE001 - table extraction is best-effort, text isn't lost
            logger.info(
                "Upload %s: table extraction failed, continuing text-only",
                paper_id,
                exc_info=True,
            )
            tables = []
        chunks.extend(chunk_tables(tables))

        if not chunks:
            _fail(db, paper, "No readable content found in this PDF.")
            return

        for chunk in chunks:
            chunk.paper_id = paper.paper_id
            chunk.embedding = embed_text(chunk.content, settings)
            db.add(chunk)

        paper.upload_status = UploadStatus.ready
        paper.status_detail = None
        db.commit()
    except Exception:  # noqa: BLE001 - never leave upload_status stuck at "processing"
        logger.warning("Upload %s: unexpected failure while processing", paper_id, exc_info=True)
        db.rollback()
        if paper is not None:
            _fail(db, paper, "Something went wrong while processing this file.")
    finally:
        db.close()
        _cleanup(pdf_path)


def _extract_title_from_text(page_text: str) -> str | None:
    """Picks the first line of page-1 text that plausibly looks like a title, skipping
    page-number/journal-header artifacts (e.g. a lone "1" or "IEEE" line) that PyMuPDF's
    flat text extraction places before the actual title on many academic PDFs. A page
    number is purely digits; a running header/journal name is typically a single word
    with no spaces — both are far shorter than a real paper title. Falls back to the
    filename-based title already set on upload (uploads.py) when no line qualifies.
    """
    for line in page_text.splitlines():
        candidate = line.strip()
        if len(candidate) < 8 or " " not in candidate:
            continue
        if candidate.replace(" ", "").isdigit():
            continue
        return candidate[:500]
    return None


def _parse_via_grobid(paper_id: int, pdf_path: str, settings: Settings) -> dict | None:
    """Returns the parsed GROBID document, or `None` when GROBID is unconfigured or the
    call failed for any reason a self-hosted parser can fail for (unreachable, timeout,
    malformed TEI, no usable content) — never raises, since a GROBID problem must always
    degrade to the PyMuPDF/pdfplumber fallback rather than fail the whole upload.
    """
    if not settings.has_grobid:
        return None
    try:
        return parse_pdf_via_grobid(pdf_path, settings)
    except (httpx.HTTPError, ET.ParseError, ValueError):
        logger.info(
            "Upload %s: GROBID parsing failed, falling back to PyMuPDF/pdfplumber",
            paper_id,
            exc_info=True,
        )
        return None


def _apply_grobid_metadata(db: Session, paper: Paper, document: dict) -> None:
    """Best-effort only: a problem populating title/authors/venue/year from GROBID's
    output must never fail an upload whose content chunks already parsed successfully.
    """
    try:
        if document.get("title"):
            paper.title = document["title"][:500]
        if document.get("abstract"):
            paper.abstract = document["abstract"]
        if document.get("venue"):
            paper.publication_venue = document["venue"][:200]
        if document.get("year"):
            paper.publication_year = document["year"]

        for position, author_info in enumerate(document.get("authors", []), start=1):
            name = author_info.get("name")
            if not name:
                continue
            author = db.query(Author).filter(func.lower(Author.name) == name.lower()).first()
            if author is None:
                author = Author(name=name, affiliation=author_info.get("affiliation"))
                db.add(author)
                db.flush()
            db.add(
                PaperAuthor(
                    paper_id=paper.paper_id, author_id=author.author_id, author_position=position
                )
            )
    except Exception:  # noqa: BLE001 - metadata is a bonus, not the point of the upload
        logger.info(
            "Upload %s: failed to apply GROBID metadata, keeping parsed content anyway",
            paper.paper_id,
            exc_info=True,
        )


def _cleanup(pdf_path: str) -> None:
    try:
        os.remove(pdf_path)
    except OSError:
        pass


def _fail(db: Session, paper: Paper, reason: str) -> None:
    paper.upload_status = UploadStatus.failed
    paper.status_detail = reason
    try:
        db.commit()
    except Exception:  # noqa: BLE001 - a failed commit here must not re-raise past
        # process_upload's own except block, which would leave upload_status stuck
        # at "processing" with no trace beyond the ASGI server log.
        logger.error(
            "Upload %s: failed to persist failure status", paper.paper_id, exc_info=True
        )
        db.rollback()
