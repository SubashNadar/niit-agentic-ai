"""Pydantic schemas for POST/GET /api/v1/uploads and DELETE /api/v1/uploads/{id}.

specs/002-user-paper-upload, contracts/uploads-api.md.
"""

from datetime import datetime

from pydantic import BaseModel

from app.db.models.paper import UploadStatus


class UploadAccepted(BaseModel):
    paper_id: int
    filename: str
    upload_status: UploadStatus


class UploadListItem(BaseModel):
    # Built explicitly in the router, not via ORM auto-mapping: `Paper` has no separate
    # `filename` column (data-model.md — the original filename becomes `title` when no
    # heading is found in the PDF), so this maps `Paper.title` -> `filename` by hand.
    paper_id: int
    filename: str
    upload_status: UploadStatus
    status_detail: str | None = None
    uploaded_at: datetime
    expires_at: datetime | None = None


class UploadListResponse(BaseModel):
    items: list[UploadListItem]
