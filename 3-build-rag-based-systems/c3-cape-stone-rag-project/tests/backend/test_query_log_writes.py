"""@pytest.mark.db: specs/004-graphite-workspace-redesign research.md #5 — QueryLog
existed since the MVP schema but was never written to until this feature. Confirms both
POST /api/v1/query and POST /api/v1/query/stream now write exactly one row per request.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.base import get_session
from app.db.models.query_log import QueryLog

pytestmark = pytest.mark.db


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def _count_query_logs(query_text: str) -> int:
    db = next(get_session())
    try:
        return db.execute(
            select(QueryLog).where(QueryLog.query_text == query_text)
        ).scalars().all().__len__()
    finally:
        db.close()


def test_non_streaming_query_writes_one_query_log_row(client: TestClient) -> None:
    marker = f"query-log-write-test-{uuid.uuid4().hex[:8]}"
    response = client.post("/api/v1/query", json={"query": marker})
    assert response.status_code == 200
    assert _count_query_logs(marker) == 1


def test_streaming_query_writes_one_query_log_row(client: TestClient) -> None:
    marker = f"query-log-write-test-stream-{uuid.uuid4().hex[:8]}"
    with client.stream("POST", "/api/v1/query/stream", json={"query": marker}) as response:
        assert response.status_code == 200
        for _ in response.iter_bytes():
            pass  # drain the stream so the generator runs to completion
    assert _count_query_logs(marker) == 1


def test_anonymous_query_writes_null_owner_id(client: TestClient) -> None:
    marker = f"query-log-write-test-anon-{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/query", json={"query": marker})

    db = next(get_session())
    try:
        row = db.execute(
            select(QueryLog).where(QueryLog.query_text == marker)
        ).scalar_one()
        assert row.owner_id is None
    finally:
        db.close()
