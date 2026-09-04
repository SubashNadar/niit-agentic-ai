"""@pytest.mark.db: GET/POST /api/v1/escalations* — the human-handoff reviewer queue
(STRATEGY.md §7). Each test creates its own escalation row directly (rather than
depending on triggering a real guardrail failure through the query pipeline) and
deletes it afterward so repeated runs don't accumulate rows in the local dev database.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.models.escalation import Escalation

pytestmark = pytest.mark.db


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def _make_escalation(db_session) -> Escalation:
    escalation = Escalation(
        conversation=[{"role": "user", "content": "What is the latency of Method X?"}],
        final_answer_attempt="Method X has 31ms latency.",
        retrieved_sources=[{"paper_id": 1, "title": "Test Paper", "score": 0.9}],
        failed_guardrails=["citation_grounding"],
        routing_trace={"route": "RAG", "confidence": 0.4},
        suggested_reviewer_expertise=[],
    )
    db_session.add(escalation)
    db_session.commit()
    db_session.refresh(escalation)
    return escalation


def _cleanup(db_session, escalation_id: uuid.UUID) -> None:
    row = db_session.get(Escalation, escalation_id)
    if row is not None:
        db_session.delete(row)
        db_session.commit()


def test_list_and_detail_return_created_escalation(client: TestClient, db_session) -> None:
    escalation = _make_escalation(db_session)
    try:
        list_response = client.get("/api/v1/escalations", params={"status": "pending"})
        assert list_response.status_code == 200
        ids = [item["escalation_id"] for item in list_response.json()]
        assert str(escalation.escalation_id) in ids

        detail_response = client.get(f"/api/v1/escalations/{escalation.escalation_id}")
        assert detail_response.status_code == 200
        body = detail_response.json()
        assert body["failed_guardrails"] == ["citation_grounding"]
        assert body["final_answer_attempt"] == "Method X has 31ms latency."
        assert body["resolution_answer"] is None
    finally:
        _cleanup(db_session, escalation.escalation_id)


def test_get_missing_escalation_returns_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/escalations/{uuid.uuid4()}")
    assert response.status_code == 404


def test_claim_then_resolve_lifecycle(client: TestClient, db_session) -> None:
    escalation = _make_escalation(db_session)
    try:
        claim_response = client.post(f"/api/v1/escalations/{escalation.escalation_id}/claim")
        assert claim_response.status_code == 200
        assert claim_response.json()["status"] == "in_review"

        # Claiming an already-claimed escalation is a conflict, not a silent no-op —
        # otherwise two reviewers could both believe they own the same packet.
        second_claim = client.post(f"/api/v1/escalations/{escalation.escalation_id}/claim")
        assert second_claim.status_code == 409

        resolve_response = client.post(
            f"/api/v1/escalations/{escalation.escalation_id}/resolve",
            json={
                "resolution_answer": "Method X has 31ms latency, confirmed against Table 2.",
                "resolution_notes": "Verified manually against the source PDF.",
            },
        )
        assert resolve_response.status_code == 200
        body = resolve_response.json()
        assert body["status"] == "resolved"
        assert body["resolution_answer"].startswith("Method X has 31ms latency")
        assert body["resolution_notes"] == "Verified manually against the source PDF."
        assert body["resolved_at"] is not None

        # Resolving an already-resolved escalation is a conflict too.
        second_resolve = client.post(f"/api/v1/escalations/{escalation.escalation_id}/resolve")
        assert second_resolve.status_code == 409
    finally:
        _cleanup(db_session, escalation.escalation_id)


def test_resolve_without_body_still_resolves(client: TestClient, db_session) -> None:
    escalation = _make_escalation(db_session)
    try:
        response = client.post(f"/api/v1/escalations/{escalation.escalation_id}/resolve")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "resolved"
        assert body["resolution_answer"] is None
    finally:
        _cleanup(db_session, escalation.escalation_id)
