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
    HALLUCINATED_SOURCE_CASES,
    NUMERIC_FIDELITY_CASES,
    ROUTING_CASES,
)
from app.eval.harness import (
    evaluate_citation_grounding,
    evaluate_hallucinated_source,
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
