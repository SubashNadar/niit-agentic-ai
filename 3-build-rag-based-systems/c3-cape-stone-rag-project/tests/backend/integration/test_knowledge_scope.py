"""@pytest.mark.db: specs/004-graphite-workspace-redesign gap analysis — explicit
knowledge-base selection (QueryRequest.paper_ids). Verifies the manual selection
actually restricts RAG/HYBRID retrieval, takes precedence over the automatic
HYBRID/session-upload heuristics, and never bypasses session isolation (Constitution
Principle VI) even when a caller supplies another session's paper id.
"""

import io
import uuid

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


def test_explicit_paper_ids_restricts_sources_to_the_selection(client: TestClient) -> None:
    # Paper 2 in the seed corpus is "Attention Is All You Need"; a broad query that
    # would normally surface multiple papers should only ever cite paper 2 when the
    # knowledge scope is explicitly restricted to it.
    response = client.post(
        "/api/v1/query",
        json={
            "query": "compare attention efficiency approaches across these papers",
            "paper_ids": [2],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert all(s["paper_id"] == 2 for s in body["sources"])
    assert all(c["paper_id"] == 2 for c in body["citations"])


def test_explicit_paper_ids_excluding_relevant_paper_omits_it(client: TestClient) -> None:
    # Scoping to a paper unrelated to the query must not fall back to searching the
    # whole corpus -- an empty/low-signal result is honest; silently ignoring the
    # scope would not be.
    response = client.post(
        "/api/v1/query",
        json={"query": "compare attention efficiency approaches", "paper_ids": [1]},
    )
    assert response.status_code == 200
    body = response.json()
    assert all(s["paper_id"] == 1 for s in body["sources"])


def test_no_explicit_selection_preserves_automatic_behavior(client: TestClient) -> None:
    # Baseline: omitting paper_ids (the default, []) must behave exactly as it did
    # before this feature -- multiple papers may be cited.
    response = client.post(
        "/api/v1/query",
        json={"query": "compare attention efficiency approaches across these papers"},
    )
    assert response.status_code == 200
    body = response.json()
    paper_ids_cited = {s["paper_id"] for s in body["sources"]}
    assert len(paper_ids_cited) >= 1  # sanity: still a well-formed response


def test_explicit_selection_never_leaks_another_sessions_upload(client: TestClient) -> None:
    run_id = uuid.uuid4().hex[:8]
    session_a = f"test-knowledge-scope-a-{run_id}"
    session_b = f"test-knowledge-scope-b-{run_id}"

    doc = fitz.open()
    doc.new_page().insert_text(
        (72, 72),
        "The Zephyr-9 prototype achieves a cruising velocity of 884 kilometers per hour.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    upload = client.post(
        "/api/v1/uploads",
        headers={"X-Session-Id": session_a},
        files={"file": ("secret.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload.status_code == 202
    uploaded_paper_id = upload.json()["paper_id"]

    # Session B explicitly asks for session A's paper id by number -- the mandatory
    # owner_session_id filter must still exclude it regardless.
    response = client.post(
        "/api/v1/query",
        headers={"X-Session-Id": session_b},
        json={
            "query": "What is the cruising velocity of the Zephyr-9 prototype?",
            "paper_ids": [uploaded_paper_id],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert uploaded_paper_id not in {s["paper_id"] for s in body["sources"]}
