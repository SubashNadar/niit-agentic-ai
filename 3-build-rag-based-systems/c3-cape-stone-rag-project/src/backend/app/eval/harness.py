"""Scorers for each labeled case set in `app/eval/dataset.py`. Every `evaluate_*`
function returns a plain-dict report: `{"metric_name": float, ..., "cases": [...]}` —
JSON-serializable as-is, printed by `scripts/run_eval.py` and asserted against by
`tests/backend/test_eval_harness.py` / `tests/backend/integration/test_eval_harness_e2e.py`.

`evaluate_routing` and the three guardrail evaluators are DB-free and call real pipeline
code directly. `evaluate_sql_answers` and `evaluate_retrieval` need a running app (real
DB, seeded corpus) and take a `TestClient`/HTTP-calling function so they exercise the
actual `/api/v1/query` endpoint rather than internal functions — a true end-to-end
retrieval-accuracy measurement, not a unit test of one retrieval stage in isolation.
"""

from typing import Any, Protocol

from app.config import Settings
from app.schemas.query import CitationStatus
from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.citation_grounding import verify_citations
from app.services.guardrails.hallucinated_source import check_hallucinated_source
from app.services.guardrails.numeric_fidelity import check_numeric_fidelity
from app.services.routing.router import route_query


def evaluate_routing(cases: list[dict[str, Any]], settings: Settings) -> dict[str, Any]:
    """Routing accuracy (README "Query routing effectiveness analysis"). Cases tagged
    `mode: "offline"` are skipped (not failed) when Azure OpenAI is configured — see
    dataset.py's module docstring for why.
    """
    results = []
    for case in cases:
        if case["mode"] == "offline" and settings.has_azure_openai:
            results.append({**case, "skipped": True})
            continue
        decision = route_query(case["query"], settings)
        correct = decision.route == case["expected_route"]
        results.append(
            {
                **case,
                "skipped": False,
                "actual_route": decision.route,
                "confidence": decision.confidence,
                "correct": correct,
            }
        )

    scored = [r for r in results if not r["skipped"]]
    accuracy = sum(1 for r in scored if r["correct"]) / len(scored) if scored else 0.0
    return {
        "metric": "routing_accuracy",
        "accuracy": accuracy,
        "scored_count": len(scored),
        "skipped_count": len(results) - len(scored),
        "cases": results,
    }


class QueryFn(Protocol):
    def __call__(self, query: str) -> dict[str, Any]: ...


def evaluate_sql_answers(cases: list[dict[str, Any]], query_fn: QueryFn) -> dict[str, Any]:
    """SQL-route answer correctness — every expected substring must appear in the
    returned `answer` text, and the route must actually be SQL (a HYBRID/RAG misroute
    that coincidentally contains the substring should not count as correct).
    """
    results = []
    for case in cases:
        response = query_fn(case["query"])
        answer = response.get("answer", "")
        route_ok = response.get("route_used") == "SQL"
        missing = [s for s in case["expect_contains"] if s not in answer]
        correct = route_ok and not missing
        results.append(
            {
                **case,
                "actual_route": response.get("route_used"),
                "actual_answer": answer,
                "missing_substrings": missing,
                "correct": correct,
            }
        )

    accuracy = sum(1 for r in results if r["correct"]) / len(results) if results else 0.0
    return {"metric": "sql_answer_accuracy", "accuracy": accuracy, "cases": results}


def evaluate_retrieval(cases: list[dict[str, Any]], query_fn: QueryFn) -> dict[str, Any]:
    """Retrieval accuracy (README "Retrieval accuracy" evaluation criterion): does the
    top-ranked source match the paper the query was written against? With only one
    abstract-chunk seeded per paper, recall@k against a 6-paper corpus is not a
    discriminating metric (nearly everything clears the relevance floor) — top-1
    precision and mean reciprocal rank are.
    """
    results = []
    for case in cases:
        response = query_fn(case["query"])
        sources = response.get("sources", [])
        paper_ids_by_rank = [s["paper_id"] for s in sources]
        expected = case["expected_top_paper_id"]
        top1_correct = bool(paper_ids_by_rank) and paper_ids_by_rank[0] == expected
        rank = paper_ids_by_rank.index(expected) + 1 if expected in paper_ids_by_rank else None
        reciprocal_rank = 1.0 / rank if rank else 0.0
        results.append(
            {
                **case,
                "actual_route": response.get("route_used"),
                "retrieved_paper_ids_by_rank": paper_ids_by_rank,
                "top1_correct": top1_correct,
                "rank_of_expected": rank,
                "reciprocal_rank": reciprocal_rank,
            }
        )

    top1_accuracy = sum(1 for r in results if r["top1_correct"]) / len(results) if results else 0.0
    mrr = sum(r["reciprocal_rank"] for r in results) / len(results) if results else 0.0
    return {
        "metric": "retrieval_accuracy",
        "top1_accuracy": top1_accuracy,
        "mean_reciprocal_rank": mrr,
        "cases": results,
    }


def evaluate_citation_grounding(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Citation-grounding guardrail effectiveness, offline path (no `settings` passed —
    see `test_guardrails_citation_grounding.py` for the LLM-judge path's own coverage).
    """
    results = []
    for case in cases:
        draft = CitationDraft(
            claim=case["claim"], node_id="eval", paper_id=1, source_text=case["source_text"]
        )
        [verified] = verify_citations([draft])
        grounded = verified.status == CitationStatus.confirmed
        correct = grounded == case["should_be_grounded"]
        results.append({**case, "actual_grounded": grounded, "correct": correct})
    return _guardrail_summary("citation_grounding", results)


def evaluate_numeric_fidelity(cases: list[dict[str, Any]]) -> dict[str, Any]:
    results = []
    for case in cases:
        draft = CitationDraft(
            claim=case["claim"], node_id="eval", paper_id=1, source_text=case["source_text"]
        )
        result = check_numeric_fidelity([draft])
        correct = result.passed == case["should_pass"]
        results.append({**case, "actual_passed": result.passed, "correct": correct})
    return _guardrail_summary("numeric_fidelity", results)


def evaluate_hallucinated_source(cases: list[dict[str, Any]]) -> dict[str, Any]:
    results = []
    for case in cases:
        draft = CitationDraft(
            claim="claim", node_id="eval", paper_id=case["paper_id"], source_text="source"
        )
        result = check_hallucinated_source([draft], case["retrieved_paper_ids"])
        correct = result.passed == case["should_pass"]
        results.append(
            {
                **case,
                # sorted(list) so the report stays JSON-serializable — check_hallucinated_source
                # itself still gets the real set above.
                "retrieved_paper_ids": sorted(case["retrieved_paper_ids"]),
                "actual_passed": result.passed,
                "correct": correct,
            }
        )
    return _guardrail_summary("hallucinated_source", results)


def _guardrail_summary(name: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    """Shared scoring for the three claim-level guardrails: catch rate (of cases
    designed to fail, how many actually got flagged) and false-positive rate (of cases
    designed to pass, how many got wrongly flagged) — both matter per constitution.md
    Principle II.
    """
    should_fail = [r for r in results if not r.get("should_pass", r.get("should_be_grounded"))]
    should_pass = [r for r in results if r.get("should_pass", r.get("should_be_grounded"))]
    catch_rate = (
        sum(1 for r in should_fail if r["correct"]) / len(should_fail) if should_fail else 1.0
    )
    false_positive_rate = (
        sum(1 for r in should_pass if not r["correct"]) / len(should_pass) if should_pass else 0.0
    )
    return {
        "metric": f"{name}_guardrail",
        "catch_rate": catch_rate,
        "false_positive_rate": false_positive_rate,
        "cases": results,
    }


def build_report(
    settings: Settings,
    query_fn: QueryFn,
    *,
    routing_cases: list[dict[str, Any]],
    sql_cases: list[dict[str, Any]],
    retrieval_cases: list[dict[str, Any]],
    grounding_cases: list[dict[str, Any]],
    numeric_cases: list[dict[str, Any]],
    hallucinated_cases: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble every scorer's output into one report — the shape `scripts/run_eval.py`
    prints and writes to disk.
    """
    return {
        "answer_mode": "full_ai" if settings.has_azure_openai else "fallback",
        "routing": evaluate_routing(routing_cases, settings),
        "sql_answers": evaluate_sql_answers(sql_cases, query_fn),
        "retrieval": evaluate_retrieval(retrieval_cases, query_fn),
        "citation_grounding": evaluate_citation_grounding(grounding_cases),
        "numeric_fidelity": evaluate_numeric_fidelity(numeric_cases),
        "hallucinated_source": evaluate_hallucinated_source(hallucinated_cases),
    }
