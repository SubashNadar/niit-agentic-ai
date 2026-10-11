"""HTTP and business-rule tests: auth, credits, ownership, billing, webhooks."""

from __future__ import annotations

import pytest

from event_planner.graph import EventPlanner
from tests.conftest import BRIEF


def _signup(client, email: str) -> dict[str, str]:
    response = client.post("/auth/signup", json={"email": email, "password": "correct-horse-1"})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _credits(client, headers) -> int:
    return client.get("/me", headers=headers).json()["credits"]


# Auth ------------------------------------------------------------------


def test_signup_login_and_me(client):
    headers = _signup(client, "a@example.com")
    assert _credits(client, headers) == 1

    login = client.post("/auth/login", json={"email": "A@example.com", "password": "correct-horse-1"})
    assert login.status_code == 200

    bad = client.post("/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"})
    assert bad.status_code == 401


def test_duplicate_email_is_rejected(client):
    _signup(client, "dup@example.com")
    again = client.post("/auth/signup", json={"email": "dup@example.com", "password": "correct-horse-1"})
    assert again.status_code == 409


def test_protected_routes_require_a_token(client):
    assert client.get("/me").status_code == 401
    assert client.post("/plans", json=BRIEF).status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


# Plans and credits -----------------------------------------------------


def test_create_fetch_list_and_adjust_costs_credits(client, auth_headers):
    created = client.post("/plans", json=BRIEF, headers=auth_headers)
    assert created.status_code == 201
    plan_id = created.json()["plan_id"]
    assert created.json()["blueprint"]["status"] == "ready"
    assert _credits(client, auth_headers) == 0

    assert client.get(f"/plans/{plan_id}", headers=auth_headers).json()["blueprint"]["brief"]["attendees"] == 200
    assert [p["id"] for p in client.get("/plans", headers=auth_headers).json()] == [plan_id]

    # Out of credits: both creating and adjusting are refused.
    assert client.post("/plans", json=BRIEF, headers=auth_headers).status_code == 402
    assert client.post(f"/plans/{plan_id}/adjust", json={"budget_inr": 15000}, headers=auth_headers).status_code == 402


def test_adjust_replans_within_reduced_budget(client, auth_headers, fake_stripe):
    plan_id = client.post("/plans", json=BRIEF, headers=auth_headers).json()["plan_id"]
    _grant(client, auth_headers, credits=3, session_id="cs_test_adjust")

    adjusted = client.post(f"/plans/{plan_id}/adjust", json={"budget_inr": 15000}, headers=auth_headers)

    assert adjusted.status_code == 200
    body = adjusted.json()["blueprint"]
    assert body["brief"]["budget_inr"] == 15000
    assert body["total_cost_inr"] <= 15000 * 0.95


def test_invalid_brief_is_rejected(client, auth_headers):
    response = client.post("/plans", json={**BRIEF, "attendees": 0}, headers=auth_headers)
    assert response.status_code == 422


def test_adjust_rejects_unknown_fields(client, auth_headers, fake_stripe):
    _grant(client, auth_headers, credits=2, session_id="cs_test_unknown")
    plan_id = client.post("/plans", json=BRIEF, headers=auth_headers).json()["plan_id"]
    response = client.post(f"/plans/{plan_id}/adjust", json={"vibes": "good"}, headers=auth_headers)
    assert response.status_code == 422


def test_plans_are_private_to_their_owner(client, auth_headers):
    plan_id = client.post("/plans", json=BRIEF, headers=auth_headers).json()["plan_id"]
    other = _signup(client, "other@example.com")

    # Same 404 as a missing plan, so IDs cannot be probed.
    assert client.get(f"/plans/{plan_id}", headers=other).status_code == 404
    assert client.post(f"/plans/{plan_id}/adjust", json={"budget_inr": 1000}, headers=other).status_code == 404
    assert client.get("/plans", headers=other).json() == []


def test_failed_planning_refunds_the_credit(client, auth_headers, monkeypatch):
    def boom(self, brief):
        raise RuntimeError("model provider down")

    monkeypatch.setattr(EventPlanner, "plan", boom)

    with pytest.raises(RuntimeError):  # TestClient re-raises unhandled server errors
        client.post("/plans", json=BRIEF, headers=auth_headers)

    assert _credits(client, auth_headers) == 1


# Billing ---------------------------------------------------------------


def test_packs_are_listed(client):
    packs = client.get("/billing/packs").json()
    assert {p["key"] for p in packs} == {"starter", "pro"}


def test_checkout_is_unavailable_without_stripe_keys(client, auth_headers):
    response = client.post("/billing/checkout", json={"pack": "starter"}, headers=auth_headers)
    assert response.status_code == 503


def test_checkout_rejects_unknown_pack(client, auth_headers):
    response = client.post("/billing/checkout", json={"pack": "enterprise"}, headers=auth_headers)
    assert response.status_code == 422


def _grant(client, headers, *, credits: int, session_id: str):
    """Simulates a verified Stripe webhook for a paid checkout session."""
    user_id = client.get("/me", headers=headers).json()["id"]
    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": session_id,
                "payment_status": "paid",
                "amount_total": 2900,
                "metadata": {"user_id": str(user_id), "credits": str(credits)},
            }
        },
    }
    return client.post("/billing/webhook", json=event, headers={"Stripe-Signature": "t=1,v1=fake"})


def test_webhook_grants_credits_and_is_idempotent(client, auth_headers, fake_stripe):
    first = _grant(client, auth_headers, credits=5, session_id="cs_test_123")
    replay = _grant(client, auth_headers, credits=5, session_id="cs_test_123")

    assert first.status_code == 200
    assert replay.status_code == 200
    assert _credits(client, auth_headers) == 1 + 5  # the replay granted nothing


def test_webhook_rejects_bad_signature(client, fake_stripe):
    response = client.post("/billing/webhook", content=b"{}", headers={"Stripe-Signature": "forged"})
    assert response.status_code == 400
