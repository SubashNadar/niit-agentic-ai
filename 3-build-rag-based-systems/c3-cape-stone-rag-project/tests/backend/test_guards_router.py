"""DB-free auth checks + @pytest.mark.db ownership-isolation checks for
/api/v1/guards — specs/004-graphite-workspace-redesign contracts/skills-guards-api.md.
Mirrors tests/backend/test_skills_router.py exactly; see that file's docstring for the
rationale.
"""

from typing import Annotated

import pytest
from fastapi import Header, HTTPException
from fastapi.testclient import TestClient

from app.dependencies import resolve_current_user


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def test_list_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/guards")
    assert response.status_code == 401


def test_create_with_malformed_token_returns_401(client: TestClient) -> None:
    response = client.post(
        "/api/v1/guards",
        headers={"Authorization": "Bearer not-a-real-token"},
        json={"name": "No speculation", "rule": "Never speculate about funding."},
    )
    assert response.status_code == 401


def _fake_current_user(authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Sign in required.")
    return authorization.removeprefix("Bearer ")


@pytest.fixture
def client_as_user_a() -> TestClient:
    from app.main import app

    app.dependency_overrides[resolve_current_user] = _fake_current_user
    try:
        client = TestClient(app)
        client.headers.update({"Authorization": "Bearer auth0|user-a"})
        yield client
    finally:
        app.dependency_overrides.pop(resolve_current_user, None)


@pytest.fixture
def client_as_user_b() -> TestClient:
    from app.main import app

    app.dependency_overrides[resolve_current_user] = _fake_current_user
    try:
        client = TestClient(app)
        client.headers.update({"Authorization": "Bearer auth0|user-b"})
        yield client
    finally:
        app.dependency_overrides.pop(resolve_current_user, None)


@pytest.mark.db
def test_create_invalid_payload_returns_422(client_as_user_a: TestClient) -> None:
    response = client_as_user_a.post("/api/v1/guards", json={"name": "", "rule": ""})
    assert response.status_code == 422


@pytest.mark.db
def test_full_crud_lifecycle_including_behavior_and_enable_toggle(
    client_as_user_a: TestClient,
) -> None:
    created = client_as_user_a.post(
        "/api/v1/guards",
        json={
            "name": "No funding speculation",
            "rule": "Never speculate about a paper's funding source.",
            "behavior": "refuse",
            "enabled": True,
        },
    )
    assert created.status_code == 201
    body = created.json()
    guard_id = body["guard_id"]
    assert body["behavior"] == "refuse"
    assert body["enabled"] is True

    listed = client_as_user_a.get("/api/v1/guards")
    assert guard_id in {g["guard_id"] for g in listed.json()["items"]}

    updated = client_as_user_a.patch(
        f"/api/v1/guards/{guard_id}", json={"behavior": "warn", "enabled": False}
    )
    assert updated.status_code == 200
    assert updated.json()["behavior"] == "warn"
    assert updated.json()["enabled"] is False
    assert updated.json()["name"] == "No funding speculation"  # untouched field preserved

    deleted = client_as_user_a.delete(f"/api/v1/guards/{guard_id}")
    assert deleted.status_code == 204

    after_delete = client_as_user_a.get("/api/v1/guards")
    assert guard_id not in {g["guard_id"] for g in after_delete.json()["items"]}


@pytest.mark.db
def test_one_user_never_sees_another_users_guard(
    client_as_user_a: TestClient, client_as_user_b: TestClient
) -> None:
    created = client_as_user_a.post(
        "/api/v1/guards", json={"name": "User A's guard", "rule": "Be careful."}
    )
    guard_id = created.json()["guard_id"]

    b_listing = client_as_user_b.get("/api/v1/guards")
    assert guard_id not in {g["guard_id"] for g in b_listing.json()["items"]}


@pytest.mark.db
def test_foreign_owned_id_404s_like_nonexistent(
    client_as_user_a: TestClient, client_as_user_b: TestClient
) -> None:
    created = client_as_user_a.post(
        "/api/v1/guards", json={"name": "User A's guard", "rule": "Be careful."}
    )
    guard_id = created.json()["guard_id"]

    real_but_not_owned = client_as_user_b.patch(
        f"/api/v1/guards/{guard_id}", json={"enabled": False}
    )
    genuinely_nonexistent = client_as_user_b.patch(
        "/api/v1/guards/00000000-0000-0000-0000-000000000000", json={"enabled": False}
    )
    assert real_but_not_owned.status_code == 404
    assert genuinely_nonexistent.status_code == 404
    assert real_but_not_owned.json() == genuinely_nonexistent.json()

    own_listing = client_as_user_a.get("/api/v1/guards")
    own_guard = next(g for g in own_listing.json()["items"] if g["guard_id"] == guard_id)
    assert own_guard["enabled"] is True
