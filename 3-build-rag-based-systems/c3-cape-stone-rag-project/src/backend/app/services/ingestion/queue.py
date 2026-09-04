"""Upload ingestion queue boundary.

MVP uploads run through FastAPI BackgroundTasks. This module centralizes that decision
so the route no longer knows how work is executed, and a durable RQ/Celery backend can
be added without changing the upload API contract.
"""

from fastapi import BackgroundTasks, HTTPException

from app.config import Settings
from app.services.ingestion.upload_pipeline import process_upload


def enqueue_upload_processing(
    paper_id: int,
    pdf_path: str,
    settings: Settings,
    background_tasks: BackgroundTasks,
) -> None:
    backend = settings.upload_processing_backend.lower()

    if backend == "background":
        background_tasks.add_task(process_upload, paper_id, pdf_path, settings)
        return

    if backend == "inline":
        process_upload(paper_id, pdf_path, settings)
        return

    raise HTTPException(
        status_code=503,
        detail=(
            f"Upload processing backend '{settings.upload_processing_backend}' is not "
            "available. Use 'background' or 'inline'."
        ),
    )
