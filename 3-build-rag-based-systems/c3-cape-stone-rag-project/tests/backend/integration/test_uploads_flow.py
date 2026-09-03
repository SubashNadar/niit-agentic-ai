"""@pytest.mark.db: specs/002-user-paper-upload, User Story 1 — upload a PDF with a
table -> it becomes ready -> a question about the table cites it -> it can be removed.
"""

import io

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db


@pytest.fixture(scope="module", autouse=True)
def _ensure_seeded():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "backend" / "scripts"))
    from seed_dev_data import seed

    seed()


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def _make_table_pdf_bytes() -> bytes:
    """A tiny synthetic PDF: a sentence of prose plus a drawn 2x2 table, built with
    PyMuPDF itself rather than a checked-in binary fixture (matches
    tests/backend/test_pdf_fallback.py's approach).
    """
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "A comparison of experimental vehicle model prototypes.")
    x0, y0, x1, y1 = 72, 150, 372, 250
    mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
    page.draw_rect(fitz.Rect(x0, y0, x1, y1))
    page.draw_line(fitz.Point(mid_x, y0), fitz.Point(mid_x, y1))
    page.draw_line(fitz.Point(x0, mid_y), fitz.Point(x1, mid_y))
    page.insert_text((x0 + 10, y0 + 20), "Model")
    page.insert_text((mid_x + 10, y0 + 20), "TopSpeedKph")
    page.insert_text((x0 + 10, mid_y + 20), "Falcon")
    page.insert_text((mid_x + 10, mid_y + 20), "312")
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_upload_ready_query_delete(client: TestClient) -> None:
    session_id = "test-session-uploads-flow"
    pdf_bytes = _make_table_pdf_bytes()

    upload_response = client.post(
        "/api/v1/uploads",
        headers={"X-Session-Id": session_id},
        files={"file": ("vehicle-models.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload_response.status_code == 202
    body = upload_response.json()
    assert body["upload_status"] == "processing"
    paper_id = body["paper_id"]

    # TestClient runs BackgroundTasks to completion before the request returns, so the
    # upload is already fully processed by the time the response above came back.
    list_response = client.get("/api/v1/uploads", headers={"X-Session-Id": session_id})
    assert list_response.status_code == 200
    items = list_response.json()["items"]
    matching = [i for i in items if i["paper_id"] == paper_id]
    assert matching, "uploaded paper not in the session's upload list"
    assert matching[0]["upload_status"] == "ready"

    # "explain" is a conceptual keyword the offline routing classifier recognizes
    # (RAG, confidence 0.65) — needed to clear the confidence gate without a real LLM.
    query_response = client.post(
        "/api/v1/query",
        headers={"X-Session-Id": session_id},
        json={"query": "Explain the top speed of the Falcon in the vehicle model comparison."},
    )
    assert query_response.status_code == 200
    query_body = query_response.json()
    cited_paper_ids = {s["paper_id"] for s in query_body["sources"]}
    assert paper_id in cited_paper_ids

    delete_response = client.delete(
        f"/api/v1/uploads/{paper_id}", headers={"X-Session-Id": session_id}
    )
    assert delete_response.status_code == 204

    list_after = client.get("/api/v1/uploads", headers={"X-Session-Id": session_id})
    assert paper_id not in {i["paper_id"] for i in list_after.json()["items"]}


def test_rejects_non_pdf_upload(client: TestClient) -> None:
    response = client.post(
        "/api/v1/uploads",
        headers={"X-Session-Id": "test-session-reject"},
        files={"file": ("notes.txt", io.BytesIO(b"just text"), "text/plain")},
    )
    assert response.status_code == 415


def test_requires_session_id_header(client: TestClient) -> None:
    response = client.post(
        "/api/v1/uploads",
        files={"file": ("paper.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert response.status_code == 400
