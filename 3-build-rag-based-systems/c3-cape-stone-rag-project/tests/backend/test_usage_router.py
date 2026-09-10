"""@pytest.mark.db: specs/004-graphite-workspace-redesign contracts/usage-api.md.
GET /api/v1/usage requires no auth (workspace-wide) and must reflect real, currently
accurate figures — never sample/placeholder data, per the spec's Edge Cases.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.base import get_session
from app.db.models.escalation import Escalation, EscalationStatus
from app.db.models.query_log import QueryLog, RouteType

pytestmark = pytest.mark.db


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def _db_session():
    return next(get_session())


def test_usage_reflects_real_query_log_and_escalation_rows(client: TestClient) -> None:
    db = _db_session()
    try:
        marker_confidence = 0.87654321
        db.add(
            QueryLog(
                query_log_id=uuid.uuid4(),
                owner_id=None,
                query_text="usage-router-test-query",
                route=RouteType.RAG,
                confidence=marker_confidence,
                entities={},
                latency_ms=42,
            )
        )
        db.add(
            Escalation(
                escalation_id=uuid.uuid4(),
                status=EscalationStatus.pending,
                conversation=[],
                final_answer_attempt=None,
                retrieved_sources=[],
                failed_guardrails=[],
                routing_trace={},
                suggested_reviewer_expertise=[],
            )
        )
        db.commit()
    finally:
        db.close()

    response = client.get("/api/v1/usage")
    assert response.status_code == 200
    body = response.json()

    assert body["queries_last_24h"] >= 1
    assert body["queries_last_7d"] >= 1
    assert body["queries_by_route"].get("RAG", 0) >= 1
    assert body["open_escalations"] >= 1
    assert isinstance(body["documents_indexed"], int)
    assert isinstance(body["documents_by_status"], dict)


def test_usage_requires_no_authentication(client: TestClient) -> None:
    # Unlike /api/v1/skills and /api/v1/guards, this endpoint is workspace-wide.
    response = client.get("/api/v1/usage")
    assert response.status_code == 200
