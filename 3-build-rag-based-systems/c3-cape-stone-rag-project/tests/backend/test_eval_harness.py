"""DB-free evaluation-harness scorers: routing accuracy (offline classifier path) and
the three claim-level guardrail effectiveness scores. See tests/backend/integration/
test_eval_harness_e2e.py for the DB-dependent SQL-answer/retrieval-accuracy scorers.

These assert real thresholds, not just "the function ran" — a regression in routing or
guardrail behavior should fail this suite, which is the point of a performance-evaluation
harness (README "Performance Evaluation" deliverable).
"""

from app.config import Settings
from app.eval.dataset import (
    CITATION_GROUNDING_CASES,
    CROSS_PAPER_REASONING_CASES,
    HALLUCINATED_SOURCE_CASES,
    NUMERIC_FIDELITY_CASES,
    ROUTING_CASES,
)
from app.eval.harness import (
    evaluate_citation_grounding,
    evaluate_cross_paper_reasoning,
    evaluate_hallucinated_source,
    evaluate_latency,
    evaluate_numeric_fidelity,
    evaluate_routing,
)


def _offline_settings() -> Settings:
    # Explicit None fields, not a bare Settings() — a developer's local .env may have
    # real Azure OpenAI credentials configured, which a bare Settings() would pick up
    # and silently route this at the real LLM classifier instead of the offline
    # keyword-heuristic path this test is meant to exercise.
    return Settings(azure_openai_api_key=None, azure_openai_endpoint=None)


def test_routing_accuracy_meets_threshold_offline() -> None:
    report = evaluate_routing(ROUTING_CASES, _offline_settings())

    assert report["skipped_count"] == 0  # nothing is Azure-only when Azure isn't configured
    failures = [c for c in report["cases"] if not c["correct"]]
    assert report["accuracy"] == 1.0, f"routing failures: {failures}"


def test_routing_offline_cases_skipped_when_azure_configured() -> None:
    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )

    report = evaluate_routing(ROUTING_CASES, settings)

    offline_case_count = sum(1 for c in ROUTING_CASES if c["mode"] == "offline")
    assert report["skipped_count"] == offline_case_count


def test_citation_grounding_guardrail_catches_bad_and_passes_good_claims() -> None:
    report = evaluate_citation_grounding(CITATION_GROUNDING_CASES)

    assert report["catch_rate"] == 1.0
    assert report["false_positive_rate"] == 0.0


def test_numeric_fidelity_guardrail_catches_fabricated_numbers() -> None:
    report = evaluate_numeric_fidelity(NUMERIC_FIDELITY_CASES)

    assert report["catch_rate"] == 1.0
    assert report["false_positive_rate"] == 0.0


def test_hallucinated_source_guardrail_catches_unretrieved_papers() -> None:
    report = evaluate_hallucinated_source(HALLUCINATED_SOURCE_CASES)

    assert report["catch_rate"] == 1.0
    assert report["false_positive_rate"] == 0.0


def test_latency_reports_percentiles_and_within_slo_rate() -> None:
    cases = [{"query": "q1", "route_family": "SQL"}, {"query": "q2", "route_family": "RAG"}]

    report = evaluate_latency(cases, lambda query: {"answer": query}, slo_seconds=8.0)

    assert len(report["cases"]) == 2
    assert report["within_slo_rate"] == 1.0
    assert report["p95_seconds"] >= report["p50_seconds"] >= 0.0
    assert report["max_seconds"] >= report["p95_seconds"]


def test_latency_flags_cases_exceeding_the_slo() -> None:
    cases = [{"query": "slow", "route_family": "RAG"}]

    # slo_seconds=0.0 guarantees a real (nonzero) elapsed time exceeds it — deterministic
    # without actually needing a slow query_fn or mocking the clock.
    report = evaluate_latency(cases, lambda query: {"answer": query}, slo_seconds=0.0)

    assert report["within_slo_rate"] == 0.0
    assert report["cases"][0]["within_slo"] is False


def test_cross_paper_reasoning_skipped_when_answer_mode_not_full_ai() -> None:
    def fake_query_fn(query: str) -> dict:
        return {"answer": "[offline stub]", "answer_mode": "fallback"}

    report = evaluate_cross_paper_reasoning(
        CROSS_PAPER_REASONING_CASES, fake_query_fn, _offline_settings()
    )

    assert report["scored_count"] == 0
    assert report["skipped_count"] == len(CROSS_PAPER_REASONING_CASES)
    assert report["pass_rate"] is None
    assert report["average_rubric_coverage"] is None
    assert all(c["skipped"] and c["skip_reason"] == "not_full_ai" for c in report["cases"])


def test_cross_paper_reasoning_scores_full_ai_answers_via_llm_judge(monkeypatch) -> None:
    cases = [
        {"query": "q1", "rubric_points": ["point A", "point B"]},
        {"query": "q2", "rubric_points": ["point C", "point D"]},
    ]

    def fake_query_fn(query: str) -> dict:
        return {"answer": f"a real synthesized answer for {query}", "answer_mode": "full_ai"}

    def fake_judge(scorable_cases, settings) -> list[dict]:
        assert len(scorable_cases) == 2
        return [
            {"points_addressed": [True, True], "coverage": 1.0, "passed": True},
            {"points_addressed": [True, False], "coverage": 0.5, "passed": False},
        ]

    monkeypatch.setattr("app.eval.harness._llm_judge_cross_paper_scores", fake_judge)

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    report = evaluate_cross_paper_reasoning(cases, fake_query_fn, settings)

    assert report["scored_count"] == 2
    assert report["skipped_count"] == 0
    assert report["pass_rate"] == 0.5
    assert report["average_rubric_coverage"] == 0.75


def test_cross_paper_reasoning_skips_rather_than_fabricates_on_judge_failure(monkeypatch) -> None:
    cases = [{"query": "q1", "rubric_points": ["a", "b"]}]

    def fake_query_fn(query: str) -> dict:
        return {"answer": "a real answer", "answer_mode": "full_ai"}

    def broken_judge(scorable_cases, settings) -> list[dict]:
        raise ValueError("malformed judge response")

    monkeypatch.setattr("app.eval.harness._llm_judge_cross_paper_scores", broken_judge)

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    report = evaluate_cross_paper_reasoning(cases, fake_query_fn, settings)

    assert report["scored_count"] == 0
    assert report["skipped_count"] == 1
    assert report["pass_rate"] is None
    assert report["cases"][0]["skip_reason"] == "judge_call_failed"
