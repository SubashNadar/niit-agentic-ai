"""Upload ingestion for specs/002-user-paper-upload: parse -> chunk -> embed ->
persist -> flip `Paper.upload_status`.

Execution is selected by `app/services/ingestion/queue.py`: FastAPI BackgroundTasks for
the local MVP path, inline for deterministic checks, and later a durable queue backend.
"""

import logging
import os

from sqlalchemy.orm import Session

from app.config import Settings
from app.db.base import SessionLocal
from app.db.models.paper import Paper, UploadStatus
from app.services.ingestion.chunking import chunk_document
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

        try:
            tables = extract_tables(pdf_path)
        except Exception:  # noqa: BLE001 - table extraction is best-effort, text isn't lost
            logger.info(
                "Upload %s: table extraction failed, continuing text-only",
                paper_id,
                exc_info=True,
            )
            tables = []

        chunks = chunk_document(pages, tables)
        if not chunks:
            _fail(db, paper, "No readable content found in this PDF.")
            return

        first_page_text = pages[0]["text"].strip()
        if first_page_text:
            paper.title = first_page_text.splitlines()[0][:500]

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


def _cleanup(pdf_path: str) -> None:
    try:
        os.remove(pdf_path)
    except OSError:
        pass


def _fail(db: Session, paper: Paper, reason: str) -> None:
    paper.upload_status = UploadStatus.failed
    paper.status_detail = reason
    db.commit()
