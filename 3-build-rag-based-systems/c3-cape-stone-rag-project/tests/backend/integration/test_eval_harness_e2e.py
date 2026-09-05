"""@pytest.mark.db: SQL-answer accuracy, retrieval top-1 accuracy, latency, and
cross-paper reasoning quality against the real seeded corpus, through the actual
/api/v1/query endpoint end to end — the DB-dependent scorers in app/eval/harness.py. See
tests/backend/test_eval_harness.py for the DB-free routing/guardrail scorers plus
cross-paper reasoning's own DB-free monkeypatched-judge coverage.
"""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.eval.dataset import (
    CROSS_PAPER_REASONING_CASES,
    LATENCY_CASES,
    RETRIEVAL_CASES,
    SQL_ANSWER_CASES,
)
from app.eval.harness import (
    evaluate_cross_paper_reasoning,
    evaluate_latency,
    evaluate_retrieval,
    evaluate_sql_answers,
)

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


def _query_fn(client: TestClient):
    def call(query: str) -> dict:
        response = client.post("/api/v1/query", json={"query": query})
        response.raise_for_status()
        return response.json()

    return call


def test_sql_answer_accuracy_is_perfect_against_seeded_corpus(client: TestClient) -> None:
    report = evaluate_sql_answers(SQL_ANSWER_CASES, _query_fn(client))

    failures = [c for c in report["cases"] if not c["correct"]]
    assert report["accuracy"] == 1.0, f"SQL answer failures: {failures}"


def test_retrieval_top1_accuracy_meets_threshold(client: TestClient) -> None:
    report = evaluate_retrieval(RETRIEVAL_CASES, _query_fn(client))

    # Sparse (full-text) retrieval carries the signal here even in offline-embedding mode
    # (see dataset.py's module docstring) — every case is phrased against near-unique
    # abstract vocabulary, so top-1 accuracy should be perfect, but a generous threshold
    # keeps this from flaking on an unrelated future change to relevance-floor tuning.
    failures = [c for c in report["cases"] if not c["top1_correct"]]
    assert report["top1_accuracy"] >= 0.8, f"retrieval failures: {failures}"


def test_latency_stays_within_the_strategy_slo(client: TestClient) -> None:
    report = evaluate_latency(LATENCY_CASES, _query_fn(client))

    failures = [c for c in report["cases"] if not c["within_slo"]]
    assert report["within_slo_rate"] == 1.0, f"latency SLO breaches: {failures}"


def test_cross_paper_reasoning_skips_without_a_real_full_ai_answer(client: TestClient) -> None:
    # A plain, unauthenticated TestClient never gets a `full_ai` answer regardless of
    # whether Azure OpenAI is configured in this environment's .env — the separate
    # AI-permission cost gate (specs/003-auth0-access-tier) denies every request with no
    # bearer token, same as tests/backend/integration/test_ai_permission_flow.py asserts
    # for /api/v1/query directly. This is exactly why scripts/run_eval.py overrides that
    # gate for its own run: without the override, this metric would always report
    # "skipped" even with real credentials configured, which is the behavior asserted
    # here — deterministic in every environment, real Azure credentials or not.
    report = evaluate_cross_paper_reasoning(
        CROSS_PAPER_REASONING_CASES, _query_fn(client), get_settings()
    )

    assert report["scored_count"] == 0
    assert report["skipped_count"] == len(CROSS_PAPER_REASONING_CASES)
