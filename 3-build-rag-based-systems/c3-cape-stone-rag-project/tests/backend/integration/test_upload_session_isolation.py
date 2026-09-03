"""@pytest.mark.db: specs/002-user-paper-upload, User Story 2 — the load-bearing test
for Constitution Principle VI. Session A's upload must be completely invisible to
session B: not listed, not retrievable, not citable, and not even distinguishable from
"doesn't exist" on delete.
"""

import io
import uuid

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db

# Unique per test run (not a fixed string) — the per-session 10-upload cap (FR-014) is
# real and enforced; a fixed session id would accumulate uploads across repeated test
# runs against a persistent dev database until it started tripping that cap itself.
_RUN_ID = uuid.uuid4().hex[:8]
SESSION_A = f"test-session-isolation-a-{_RUN_ID}"
SESSION_B = f"test-session-isolation-b-{_RUN_ID}"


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


def _make_pdf_bytes(sentence: str) -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), sentence)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture
def uploaded_paper_id(client: TestClient) -> int:
    """A paper uploaded under SESSION_A, fully processed by the time this returns
    (TestClient runs BackgroundTasks to completion within the request)."""
    pdf_bytes = _make_pdf_bytes(
        "The Zephyr-9 prototype achieves a cruising velocity of 884 kilometers per hour, "
        "a figure unique to this document and no other paper in the corpus."
    )
    response = client.post(
        "/api/v1/uploads",
        headers={"X-Session-Id": SESSION_A},
        files={"file": ("session-a-secret.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert response.status_code == 202
    return response.json()["paper_id"]


def test_other_session_cannot_list_the_upload(client: TestClient, uploaded_paper_id: int) -> None:
    response = client.get("/api/v1/uploads", headers={"X-Session-Id": SESSION_B})
    assert response.status_code == 200
    assert response.json()["items"] == []

    # Sanity check: the owning session DOES see it, proving the emptiness above is
    # isolation, not a bug that hides uploads from everyone.
    own_response = client.get("/api/v1/uploads", headers={"X-Session-Id": SESSION_A})
    assert uploaded_paper_id in {i["paper_id"] for i in own_response.json()["items"]}


def test_other_session_query_never_cites_the_upload(
    client: TestClient, uploaded_paper_id: int
) -> None:
    question = {
        "query": "Explain the cruising velocity of the Zephyr-9 prototype in kilometers per hour."
    }

    # The owning session finds it.
    response_a = client.post("/api/v1/query", headers={"X-Session-Id": SESSION_A}, json=question)
    assert response_a.status_code == 200
    assert uploaded_paper_id in {s["paper_id"] for s in response_a.json()["sources"]}

    # A different session asking the identical question must never see it.
    response_b = client.post("/api/v1/query", headers={"X-Session-Id": SESSION_B}, json=question)
    assert response_b.status_code == 200
    assert uploaded_paper_id not in {s["paper_id"] for s in response_b.json()["sources"]}
    assert not any(
        c["paper_id"] == uploaded_paper_id for c in response_b.json()["citations"]
    )

    # No session id at all (shared-corpus-only client) must also never see it.
    response_anon = client.post("/api/v1/query", json=question)
    assert response_anon.status_code == 200
    assert uploaded_paper_id not in {s["paper_id"] for s in response_anon.json()["sources"]}


def test_other_session_delete_gets_the_same_404_as_nonexistent(
    client: TestClient, uploaded_paper_id: int
) -> None:
    real_but_not_owned = client.delete(
        f"/api/v1/uploads/{uploaded_paper_id}", headers={"X-Session-Id": SESSION_B}
    )
    genuinely_nonexistent = client.delete(
        "/api/v1/uploads/999999999", headers={"X-Session-Id": SESSION_B}
    )
    assert real_but_not_owned.status_code == 404
    assert genuinely_nonexistent.status_code == 404
    # Same message template for both (only the id differs) -- neither response may say
    # anything that would let session B distinguish "exists, but isn't yours" from
    # "doesn't exist at all".
    assert real_but_not_owned.json()["detail"] == f"Upload {uploaded_paper_id} not found."
    assert genuinely_nonexistent.json()["detail"] == "Upload 999999999 not found."

    # The paper must still exist for its actual owner after the failed cross-session
    # delete attempt.
    own_list = client.get("/api/v1/uploads", headers={"X-Session-Id": SESSION_A})
    assert uploaded_paper_id in {i["paper_id"] for i in own_list.json()["items"]}
