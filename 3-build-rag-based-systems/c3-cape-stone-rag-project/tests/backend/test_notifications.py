"""DB-free tests for escalation notification delivery."""

import uuid

import httpx

from app.config import Settings
from app.db.models.escalation import Escalation
from app.services.integrations.notifications import notify_escalation


def _escalation() -> Escalation:
    return Escalation(
        escalation_id=uuid.uuid4(),
        conversation=[{"role": "user", "content": "How many papers cite BERT?"}],
        final_answer_attempt="12 papers cite it.",
        retrieved_sources=[],
        failed_guardrails=["numeric_fidelity"],
        routing_trace={"route": "SQL", "confidence": 0.42},
        suggested_reviewer_expertise=[],
    )


def test_noop_when_webhook_unset() -> None:
    settings = Settings(slack_escalation_webhook_url=None)
    # No monkeypatch here on purpose: if this ever tried a real network call it would
    # fail loudly (None isn't a valid URL), so a clean pass proves it's a true no-op.
    notify_escalation(_escalation(), settings)


def test_posts_to_configured_webhook(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return FakeResponse()

    monkeypatch.setattr("app.services.integrations.notifications.httpx.post", fake_post)

    settings = Settings(
        slack_escalation_webhook_url="https://hooks.slack.example/T000/B000/xyz",
        notification_timeout_seconds=2.5,
    )
    escalation = _escalation()
    notify_escalation(escalation, settings)

    assert len(calls) == 1
    url, payload, timeout = calls[0]
    assert url == "https://hooks.slack.example/T000/B000/xyz"
    assert timeout == 2.5
    assert str(escalation.escalation_id) in payload["text"]
    assert "numeric_fidelity" in payload["text"]
    assert "How many papers cite BERT?" in payload["text"]


def test_delivery_failure_is_swallowed_not_raised(monkeypatch) -> None:
    def broken_post(url, json, timeout):
        raise httpx.HTTPError("boom")

    monkeypatch.setattr("app.services.integrations.notifications.httpx.post", broken_post)

    settings = Settings(slack_escalation_webhook_url="https://hooks.slack.example/T000/B000/xyz")

    notify_escalation(_escalation(), settings)  # must not raise
