"""@pytest.mark.db: end-to-end proof that POST /api/v1/query never blocks, errors, or
hangs on an unpermitted request — the actual routes, not just resolve_ai_permission() in
isolation (see tests/backend/test_ai_permission_gate.py for the unit-level coverage).
Constitution Principle VII, specs/003-auth0-access-tier User Story 2.
"""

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


def test_no_authorization_header_gets_full_fallback_answer(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query", json={"query": "How many papers were published in 2019?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["answer_mode"] == "fallback"
    assert isinstance(body["answer"], str) and body["answer"]


def test_invalid_bearer_token_gets_identical_fallback_answer_not_an_error(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/query",
        json={"query": "How many papers were published in 2019?"},
        headers={"Authorization": "Bearer this-is-not-a-valid-token"},
    )
    # Same status, same shape as the no-header case -- an invalid credential must be
    # indistinguishable from "didn't try," never a 401/403/500.
    assert response.status_code == 200
    body = response.json()
    assert body["answer_mode"] == "fallback"
    assert isinstance(body["answer"], str) and body["answer"]


def test_invalid_token_on_stream_endpoint_still_completes_and_reports_fallback(
    client: TestClient,
) -> None:
    with client.stream(
        "POST",
        "/api/v1/query/stream",
        json={"query": "How many papers were published in 2019?"},
        headers={"Authorization": "Bearer this-is-not-a-valid-token"},
    ) as response:
        assert response.status_code == 200
        done_data = None
        for line in response.iter_lines():
            if line.startswith("data: ") and '"answer_mode"' in line:
                import json

                done_data = json.loads(line[len("data: ") :])

    assert done_data is not None, "done event with answer_mode was never emitted"
    assert done_data["answer_mode"] == "fallback"
