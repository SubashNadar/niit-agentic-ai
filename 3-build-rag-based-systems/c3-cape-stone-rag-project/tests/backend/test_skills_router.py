"""DB-free auth checks + @pytest.mark.db ownership-isolation checks for
/api/v1/skills — specs/004-graphite-workspace-redesign contracts/skills-guards-api.md.

Ownership isolation here is the same category of load-bearing test as
tests/backend/integration/test_upload_session_isolation.py's session isolation, applied
to the new Auth0-subject identity axis (constitution Principle IX) instead of
X-Session-Id: one user's Skills must be completely invisible to another, and a
foreign-owned id must 404 exactly like a nonexistent one.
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
    response = client.get("/api/v1/skills")
    assert response.status_code == 401


def test_create_with_malformed_token_returns_401(client: TestClient) -> None:
    response = client.post(
        "/api/v1/skills",
        headers={"Authorization": "Bearer not-a-real-token"},
        json={"name": "Bullets only", "instructions": "Answer in bullet points."},
    )
    assert response.status_code == 401


def _fake_current_user(authorization: Annotated[str | None, Header()] = None) -> str:
    """Test-only stand-in for real Auth0 JWT verification: the owner id is just
    whatever follows "Bearer ", literally. `app.dependency_overrides` is a single
    shared dict on the `app` singleton, not per-TestClient — a per-user *override
    function* can't coexist across two clients used in the same test, so identity
    here is carried per-request (in the header) through one shared override instead.
    """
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
    response = client_as_user_a.post("/api/v1/skills", json={"name": "", "instructions": ""})
    assert response.status_code == 422


@pytest.mark.db
def test_full_crud_lifecycle(client_as_user_a: TestClient) -> None:
    created = client_as_user_a.post(
        "/api/v1/skills",
        json={"name": "Bullets only", "instructions": "Answer in bullet points.", "enabled": True},
    )
    assert created.status_code == 201
    body = created.json()
    skill_id = body["skill_id"]
    assert body["name"] == "Bullets only"
    assert body["enabled"] is True

    listed = client_as_user_a.get("/api/v1/skills")
    assert listed.status_code == 200
    assert skill_id in {s["skill_id"] for s in listed.json()["items"]}

    updated = client_as_user_a.patch(f"/api/v1/skills/{skill_id}", json={"enabled": False})
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False
    assert updated.json()["name"] == "Bullets only"  # untouched field preserved

    deleted = client_as_user_a.delete(f"/api/v1/skills/{skill_id}")
    assert deleted.status_code == 204

    after_delete = client_as_user_a.get("/api/v1/skills")
    assert skill_id not in {s["skill_id"] for s in after_delete.json()["items"]}


@pytest.mark.db
def test_one_user_never_sees_another_users_skill(
    client_as_user_a: TestClient, client_as_user_b: TestClient
) -> None:
    created = client_as_user_a.post(
        "/api/v1/skills", json={"name": "User A's skill", "instructions": "Be terse."}
    )
    skill_id = created.json()["skill_id"]

    b_listing = client_as_user_b.get("/api/v1/skills")
    assert skill_id not in {s["skill_id"] for s in b_listing.json()["items"]}


@pytest.mark.db
def test_foreign_owned_id_404s_like_nonexistent(
    client_as_user_a: TestClient, client_as_user_b: TestClient
) -> None:
    created = client_as_user_a.post(
        "/api/v1/skills", json={"name": "User A's skill", "instructions": "Be terse."}
    )
    skill_id = created.json()["skill_id"]

    real_but_not_owned = client_as_user_b.patch(
        f"/api/v1/skills/{skill_id}", json={"enabled": False}
    )
    genuinely_nonexistent = client_as_user_b.patch(
        "/api/v1/skills/00000000-0000-0000-0000-000000000000", json={"enabled": False}
    )
    assert real_but_not_owned.status_code == 404
    assert genuinely_nonexistent.status_code == 404
    assert real_but_not_owned.json() == genuinely_nonexistent.json()

    # Still there for its actual owner, untouched by the failed cross-owner update.
    own_listing = client_as_user_a.get("/api/v1/skills")
    own_skill = next(s for s in own_listing.json()["items"] if s["skill_id"] == skill_id)
    assert own_skill["enabled"] is True
