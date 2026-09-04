"""DB-free tests for the upload ingestion queue boundary."""

from fastapi import BackgroundTasks, HTTPException

from app.config import Settings
from app.services.ingestion.queue import enqueue_upload_processing


def test_background_backend_schedules_processing(monkeypatch) -> None:
    calls = []

    def fake_add_task(func, *args) -> None:
        calls.append((func.__name__, args))

    background_tasks = BackgroundTasks()
    monkeypatch.setattr(background_tasks, "add_task", fake_add_task)

    enqueue_upload_processing(
        7,
        "/tmp/paper.pdf",
        Settings(upload_processing_backend="background"),
        background_tasks,
    )

    assert calls == [("process_upload", (7, "/tmp/paper.pdf", Settings()))]


def test_inline_backend_runs_processing_immediately(monkeypatch) -> None:
    calls = []

    def fake_process_upload(paper_id: int, pdf_path: str, settings: Settings) -> None:
        calls.append((paper_id, pdf_path, settings.upload_processing_backend))

    monkeypatch.setattr("app.services.ingestion.queue.process_upload", fake_process_upload)

    enqueue_upload_processing(
        7,
        "/tmp/paper.pdf",
        Settings(upload_processing_backend="inline"),
        BackgroundTasks(),
    )

    assert calls == [(7, "/tmp/paper.pdf", "inline")]


def test_unknown_backend_returns_service_unavailable() -> None:
    try:
        enqueue_upload_processing(
            7,
            "/tmp/paper.pdf",
            Settings(upload_processing_backend="rq"),
            BackgroundTasks(),
        )
    except HTTPException as exc:
        assert exc.status_code == 503
        assert "not available" in exc.detail
    else:
        raise AssertionError("expected HTTPException")
