"""DB-free tests for custom Guard evaluation (specs/004-graphite-workspace-redesign
research.md #3), mirroring tests/backend/test_guardrails_citation_grounding.py's
structure since custom_guard.py deliberately mirrors citation_grounding.py's dual-path
shape.
"""

import uuid

from app.config import Settings
from app.db.models.guard import Guard, GuardBehavior
from app.services.guardrails.custom_guard import evaluate_guards


def _guard(name: str, rule: str, behavior: GuardBehavior = GuardBehavior.refuse) -> Guard:
    return Guard(
        guard_id=uuid.uuid4(),
        owner_id="auth0|test-user",
        name=name,
        rule=rule,
        behavior=behavior,
        enabled=True,
    )


def _offline_settings() -> Settings:
    # Explicit None fields, not a bare Settings() -- see citation_grounding's test file
    # for why (a developer's local .env may have real credentials configured).
    return Settings(azure_openai_api_key=None, azure_openai_endpoint=None)


def test_empty_guard_list_returns_no_results() -> None:
    assert evaluate_guards("Some answer.", [], _offline_settings()) == []


def test_offline_fallback_passes_when_answer_never_touches_the_topic() -> None:
    guard = _guard(
        "No funding speculation", "Never speculate about a paper's funding source."
    )
    answer = "The model achieves 92% accuracy on the benchmark dataset."

    results = evaluate_guards(answer, [guard], _offline_settings())

    assert len(results) == 1
    assert results[0].name == "No funding speculation"
    assert results[0].passed is True


def test_offline_fallback_flags_when_answer_overlaps_the_forbidden_topic() -> None:
    guard = _guard(
        "No funding speculation", "Never speculate about a paper's funding source."
    )
    answer = "This paper's funding source was likely a government research grant."

    results = evaluate_guards(answer, [guard], _offline_settings())

    assert results[0].passed is False


def test_llm_judge_used_when_azure_openai_configured(monkeypatch) -> None:
    guards = [
        _guard("Guard one", "Never mention competitor products."),
        _guard("Guard two", "Never speculate about funding."),
    ]

    def fake_verdicts(guards_arg, answer, settings):
        assert len(guards_arg) == 2
        return [(False, "no violation"), (True, "violated the rule")]

    monkeypatch.setattr(
        "app.services.guardrails.custom_guard._llm_judge_verdicts", fake_verdicts
    )

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    results = evaluate_guards("some answer", guards, settings)

    assert results[0].passed is True
    assert results[1].passed is False
    assert results[1].detail == "violated the rule"


def test_falls_back_to_offline_check_when_llm_judge_fails(monkeypatch) -> None:
    guard = _guard(
        "No funding speculation", "Never speculate about a paper's funding source."
    )
    answer = "The model achieves 92% accuracy on the benchmark dataset."

    def broken_verdicts(guards_arg, answer_arg, settings):
        raise ValueError("malformed judge response")

    monkeypatch.setattr(
        "app.services.guardrails.custom_guard._llm_judge_verdicts", broken_verdicts
    )

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    results = evaluate_guards(answer, [guard], settings)

    # Falls back to the deterministic topic-overlap check rather than dropping/skipping
    # evaluation entirely (constitution Principle IV's spirit, extended to this guard).
    assert results[0].passed is True
