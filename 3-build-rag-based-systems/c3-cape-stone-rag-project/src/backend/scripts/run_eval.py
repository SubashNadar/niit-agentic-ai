"""Run the performance-evaluation harness (app/eval/) against a live seeded DB and print
a scored report. This is the human-readable counterpart to
tests/backend/test_eval_harness.py and tests/backend/integration/test_eval_harness_e2e.py,
which assert the same metrics as regression gates in CI.

Usage:
    cd src/backend && uv run python scripts/run_eval.py [--out path/to/report.json]

Requires a reachable Postgres with the seed data loaded (runs the seed script itself,
idempotently, if not already loaded — see scripts/seed_dev_data.py). Works with zero API
keys; set AZURE_OPENAI_API_KEY/AZURE_OPENAI_ENDPOINT first to additionally score the real
LLM-classifier/generation/citation-judge paths (including the cross-paper reasoning
metric, which has no offline substitute) instead of their offline fallbacks.
"""

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.dependencies import resolve_ai_permission  # noqa: E402
from app.eval.dataset import (  # noqa: E402
    CITATION_GROUNDING_CASES,
    HALLUCINATED_SOURCE_CASES,
    NUMERIC_FIDELITY_CASES,
    RETRIEVAL_CASES,
    ROUTING_CASES,
    SQL_ANSWER_CASES,
)
from app.eval.harness import build_report  # noqa: E402

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")


def _query_fn(client):
    def call(query: str) -> dict:
        response = client.post("/api/v1/query", json={"query": query})
        response.raise_for_status()
        return response.json()

    return call


def _print_report(report: dict) -> None:
    print(f"\nResearchHub evaluation report — answer_mode={report['answer_mode']}\n" + "=" * 60)

    routing = report["routing"]
    print(
        f"Routing accuracy:        {routing['accuracy']:.0%} "
        f"({routing['scored_count']} scored, {routing['skipped_count']} skipped)"
    )
    for case in routing["cases"]:
        if case["skipped"]:
            continue
        mark = "PASS" if case["correct"] else "FAIL"
        print(
            f"  [{mark}] {case['query']!r} -> {case['actual_route']} "
            f"(want {case['expected_route']})"
        )

    sql = report["sql_answers"]
    print(f"\nSQL answer accuracy:     {sql['accuracy']:.0%}")
    for case in sql["cases"]:
        mark = "PASS" if case["correct"] else "FAIL"
        print(f"  [{mark}] {case['query']!r}")
        if not case["correct"]:
            print(f"         missing: {case['missing_substrings']}, route={case['actual_route']}")

    retrieval = report["retrieval"]
    print(
        f"\nRetrieval top-1 accuracy: {retrieval['top1_accuracy']:.0%}  "
        f"(MRR {retrieval['mean_reciprocal_rank']:.2f})"
    )
    for case in retrieval["cases"]:
        mark = "PASS" if case["top1_correct"] else "FAIL"
        print(
            f"  [{mark}] {case['query']!r} -> ranked {case['retrieved_paper_ids_by_rank']} "
            f"(want paper {case['expected_top_paper_id']} first)"
        )

    for key, label in (
        ("citation_grounding", "Citation-grounding guardrail"),
        ("numeric_fidelity", "Numeric-fidelity guardrail"),
        ("hallucinated_source", "Hallucinated-source guardrail"),
    ):
        g = report[key]
        print(
            f"\n{label}: catch_rate={g['catch_rate']:.0%} "
            f"false_positive_rate={g['false_positive_rate']:.0%}"
        )
        for case in g["cases"]:
            mark = "PASS" if case["correct"] else "FAIL"
            print(f"  [{mark}] {case['name']}")

    latency = report["latency"]
    print(
        f"\nLatency (SLO {latency['slo_seconds']:.0f}s): p50={latency['p50_seconds']:.2f}s "
        f"p95={latency['p95_seconds']:.2f}s max={latency['max_seconds']:.2f}s "
        f"within_slo={latency['within_slo_rate']:.0%}"
    )
    for case in latency["cases"]:
        mark = "PASS" if case["within_slo"] else "FAIL"
        print(
            f"  [{mark}] {case['route_family']:>6} {case['latency_seconds']:.2f}s "
            f"{case['query']!r}"
        )

    cross_paper = report["cross_paper_reasoning"]
    if cross_paper["scored_count"] == 0:
        reasons = {c.get("skip_reason") for c in cross_paper["cases"]}
        if reasons == {"not_full_ai"}:
            why = "no case got a real full_ai answer (Azure unconfigured, or AI-permission denied)"
        elif reasons == {"judge_call_failed"}:
            why = "the LLM-judge call itself failed for every case — see the warning log above"
        else:
            why = f"skip_reason(s): {sorted(reasons)}"
        count = cross_paper["skipped_count"]
        print(f"\nCross-paper reasoning quality: skipped ({count} case(s) — {why})")
    else:
        print(
            f"\nCross-paper reasoning quality: pass_rate={cross_paper['pass_rate']:.0%} "
            f"avg_coverage={cross_paper['average_rubric_coverage']:.0%} "
            f"({cross_paper['scored_count']} scored, {cross_paper['skipped_count']} skipped)"
        )
    for case in cross_paper["cases"]:
        if case["skipped"]:
            print(f"  [SKIP:{case['skip_reason']}] {case['query']!r}")
            continue
        mark = "PASS" if case["passed"] else "FAIL"
        print(f"  [{mark}] {case['query']!r} -> coverage {case['coverage']:.0%}")

    print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=str, default=None, help="Optional path to write the JSON report to."
    )
    args = parser.parse_args()

    from seed_dev_data import seed

    seed()

    from fastapi.testclient import TestClient

    from app.main import app

    settings = get_settings()
    if settings.has_azure_openai:
        # specs/003-auth0-access-tier's AI-permission gate exists to stop anonymous
        # production traffic from spending API credits — it's orthogonal to whether an
        # operator has explicitly configured Azure OpenAI for their own eval run, and
        # this script has no browser to complete a real Auth0 login through. Configuring
        # Azure credentials here is itself the opt-in; without this override, an
        # environment that also has Auth0 configured (e.g. this repo's own dev setup)
        # would silently score every case against the offline fallback despite Azure
        # being available, and cross_paper_reasoning would always report "skipped."
        app.dependency_overrides[resolve_ai_permission] = lambda: True

    client = TestClient(app)

    report = build_report(
        settings,
        _query_fn(client),
        routing_cases=ROUTING_CASES,
        sql_cases=SQL_ANSWER_CASES,
        retrieval_cases=RETRIEVAL_CASES,
        grounding_cases=CITATION_GROUNDING_CASES,
        numeric_cases=NUMERIC_FIDELITY_CASES,
        hallucinated_cases=HALLUCINATED_SOURCE_CASES,
    )

    _print_report(report)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2))
        print(f"Full report written to {out_path}")


if __name__ == "__main__":
    main()
