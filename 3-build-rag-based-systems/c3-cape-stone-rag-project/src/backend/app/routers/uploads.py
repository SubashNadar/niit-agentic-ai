"""POST/GET /api/v1/uploads, DELETE /api/v1/uploads/{paper_id} — specs/002-user-paper-upload.

Session isolation (Constitution Principle VI) is enforced identically to the query
routes: every read/write here is scoped to the requesting `X-Session-Id`, never optional.
"""

import tempfile
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile
from sqlalchemy import delete, func, select

from app.db.models.paper import Paper, UploadStatus
from app.dependencies import AppSettings, DbSession, SessionId
from app.schemas.upload import UploadAccepted, UploadListItem, UploadListResponse
from app.services.ingestion.queue import enqueue_upload_processing

router = APIRouter(prefix="/api/v1/uploads", tags=["uploads"])

_MAX_FILE_BYTES = 20 * 1024 * 1024  # FR-014
_MAX_UPLOADS_PER_SESSION = 10  # FR-014
_EXPIRY = timedelta(hours=24)  # FR-015


def _require_session_id(session_id: str | None) -> str:
    if not session_id:
        raise HTTPException(status_code=400, detail="X-Session-Id header is required.")
    return session_id


def _sweep_expired(db: DbSession) -> None:
    """research.md item 7: opportunistic cleanup on every upload request. Read-time
    filtering (the session-scope filter in vector_retriever.py etc.) already
    guarantees correctness on its own — this just reclaims storage.
    """
    db.execute(
        delete(Paper).where(Paper.owner_session_id.is_not(None), Paper.expires_at <= func.now())
    )
    db.commit()


def _active_upload_count(db: DbSession, session_id: str) -> int:
    return db.execute(
        select(func.count())
        .select_from(Paper)
        .where(
            Paper.owner_session_id == session_id,
            (Paper.expires_at.is_(None)) | (Paper.expires_at > func.now()),
        )
    ).scalar_one()


@router.post("", response_model=UploadAccepted, status_code=202)
def create_upload(
    db: DbSession,
    settings: AppSettings,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    session_id: SessionId = None,
) -> UploadAccepted:
    session_id = _require_session_id(session_id)
    _sweep_expired(db)

    is_pdf = file.content_type == "application/pdf" or (file.filename or "").lower().endswith(
        ".pdf"
    )
    if not is_pdf:
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")

    contents = file.file.read(_MAX_FILE_BYTES + 1)
    if len(contents) > _MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 20MB limit.")

    if _active_upload_count(db, session_id) >= _MAX_UPLOADS_PER_SESSION:
        raise HTTPException(
            status_code=429,
            detail=f"You've reached the {_MAX_UPLOADS_PER_SESSION}-file limit for this session.",
        )

    filename = file.filename or "upload.pdf"
    paper = Paper(
        title=filename,
        owner_session_id=session_id,
        upload_status=UploadStatus.processing,
        # Naive UTC, matching the rest of the schema's DateTime columns (no tz=True).
        expires_at=datetime.now(UTC).replace(tzinfo=None) + _EXPIRY,
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    enqueue_upload_processing(paper.paper_id, tmp_path, settings, background_tasks)

    return UploadAccepted(
        paper_id=paper.paper_id, filename=filename, upload_status=UploadStatus.processing
    )


@router.get("", response_model=UploadListResponse)
def list_uploads(db: DbSession, session_id: SessionId = None) -> UploadListResponse:
    session_id = _require_session_id(session_id)
    _sweep_expired(db)

    stmt = (
        select(Paper)
        .where(
            Paper.owner_session_id == session_id,
            (Paper.expires_at.is_(None)) | (Paper.expires_at > func.now()),
        )
        .order_by(Paper.created_at.desc())
    )
    papers = db.execute(stmt).scalars().all()
    return UploadListResponse(
        items=[
            UploadListItem(
                paper_id=p.paper_id,
                filename=p.title,
                upload_status=p.upload_status or UploadStatus.processing,
                status_detail=p.status_detail,
                uploaded_at=p.created_at,
                expires_at=p.expires_at,
            )
            for p in papers
        ]
    )


@router.delete("/{paper_id}", status_code=204)
def delete_upload(paper_id: int, db: DbSession, session_id: SessionId = None) -> None:
    session_id = _require_session_id(session_id)

    paper = db.get(Paper, paper_id)
    # Identical 404 whether the paper doesn't exist, belongs to the shared corpus, or
    # belongs to a different session (Principle VI — existence must not leak).
    if paper is None or paper.owner_session_id != session_id:
        raise HTTPException(status_code=404, detail=f"Upload {paper_id} not found.")

    db.delete(paper)  # cascade-deletes its Chunk rows via the existing FK
    db.commit()
