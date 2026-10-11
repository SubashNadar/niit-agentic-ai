"""Shared fixtures. Every test runs offline (no LLM keys, no Stripe keys) against a temp SQLite DB."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from event_planner.api import create_app
from event_planner.config import Settings


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def fake_stripe(monkeypatch):
    """Replaces Stripe signature verification: accepts only the test signature and parses the JSON body."""
    from event_planner import api

    def verify(settings, payload, signature):
        if signature != "t=1,v1=fake":
            raise ValueError("bad signature")
        return json.loads(payload)

    monkeypatch.setattr(api, "verify_webhook", verify)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        environment="development",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        jwt_secret="test-secret-" + "x" * 40,
        cors_origins=("http://localhost:5173",),
    )


@pytest.fixture
def client(settings) -> TestClient:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client) -> dict[str, str]:
    response = client.post("/auth/signup", json={"email": "owner@example.com", "password": "correct-horse-1"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


BRIEF = {
    "event_type": "AI workshop",
    "objective": "Hands-on introduction to agentic AI",
    "attendees": 200,
    "budget_inr": 50000,
    "duration_hours": 6,
    "city": "Bengaluru",
}
