"""DB-free tests for Jira issue creation on escalation."""

import uuid

import httpx

from app.config import Settings
from app.db.models.escalation import Escalation
from app.services.integrations.jira_client import create_jira_issue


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


def _configured_settings(**overrides) -> Settings:
    return Settings(
        jira_base_url="https://researchhub.atlassian.net",
        jira_email="bot@researchhub.example",
        jira_api_token="fake-token",
        jira_project_key="RH",
        **overrides,
    )


def test_noop_when_unconfigured() -> None:
    settings = Settings(
        jira_base_url=None, jira_email=None, jira_api_token=None, jira_project_key=None
    )
    # No monkeypatch here on purpose: if this ever tried a real network call it would
    # fail loudly (None isn't a valid URL), so a clean pass proves it's a true no-op.
    assert create_jira_issue(_escalation(), settings) is None


def test_noop_when_partially_configured() -> None:
    # Every one of the four settings is required; missing just the project key must
    # still be a no-op, not a request with a null project.
    settings = Settings(
        jira_base_url="https://researchhub.atlassian.net",
        jira_email="bot@researchhub.example",
        jira_api_token="fake-token",
        jira_project_key=None,
    )
    assert create_jira_issue(_escalation(), settings) is None


def test_creates_issue_via_configured_api(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"id": "10001", "key": "RH-1", "self": "https://researchhub.atlassian.net/rest/api/3/issue/10001"}

    def fake_post(url, json, auth, timeout):
        calls.append((url, json, auth, timeout))
        return FakeResponse()

    monkeypatch.setattr("app.services.integrations.jira_client.httpx.post", fake_post)

    settings = _configured_settings(jira_timeout_seconds=4.0)
    escalation = _escalation()
    result = create_jira_issue(escalation, settings)

    assert len(calls) == 1
    url, payload, auth, timeout = calls[0]
    assert url == "https://researchhub.atlassian.net/rest/api/3/issue"
    assert auth == ("bot@researchhub.example", "fake-token")
    assert timeout == 4.0
    assert payload["fields"]["project"] == {"key": "RH"}
    assert payload["fields"]["issuetype"] == {"name": "Task"}
    assert str(escalation.escalation_id) in payload["fields"]["summary"]
    description_text = " ".join(
        block["text"]
        for paragraph in payload["fields"]["description"]["content"]
        for block in paragraph["content"]
    )
    assert "numeric_fidelity" in description_text
    assert "How many papers cite BERT?" in description_text
    assert result == {"id": "10001", "key": "RH-1", "self": "https://researchhub.atlassian.net/rest/api/3/issue/10001"}


def test_delivery_failure_is_swallowed_not_raised(monkeypatch) -> None:
    def broken_post(url, json, auth, timeout):
        raise httpx.HTTPError("boom")

    monkeypatch.setattr("app.services.integrations.jira_client.httpx.post", broken_post)

    settings = _configured_settings()

    assert create_jira_issue(_escalation(), settings) is None  # must not raise
