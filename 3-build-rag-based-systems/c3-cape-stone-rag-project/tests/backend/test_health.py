"""DB-free: /health must respond even when Postgres is unreachable (degraded, not a 500)."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_responds_without_crashing() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db"] in ("ok", "unreachable")
