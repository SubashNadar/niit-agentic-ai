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

import json
import time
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


def _percentile(sorted_values: list[float], fraction: float) -> float:
    """Nearest-rank percentile. No numpy dependency for half a dozen samples — matches
    this harness's existing dependency-light approach (see app/eval/__init__.py).
    """
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, round(fraction * (len(sorted_values) - 1)))
    return sorted_values[index]


def evaluate_latency(
    cases: list[dict[str, Any]], query_fn: QueryFn, slo_seconds: float = 8.0
) -> dict[str, Any]:
    """Per-request latency against STRATEGY.md §6's stated full-pipeline budget
    ("3-8 seconds", route -> retrieve -> rerank -> generate -> verify, non-streaming).
    `cases` is typically `dataset.LATENCY_CASES` — one query per route family, so the
    SLO is checked across the pipeline's real latency range rather than just its
    cheapest (SQL) path. Timed around the actual `/api/v1/query` call via `query_fn`,
    same as `evaluate_sql_answers`/`evaluate_retrieval` — a true end-to-end measurement,
    not a unit-level timing of one stage.
    """
    results = []
    for case in cases:
        start = time.perf_counter()
        query_fn(case["query"])
        elapsed = time.perf_counter() - start
        results.append(
            {**case, "latency_seconds": round(elapsed, 3), "within_slo": elapsed <= slo_seconds}
        )

    latencies = sorted(r["latency_seconds"] for r in results)
    within_slo_count = sum(1 for r in results if r["within_slo"])
    return {
        "metric": "latency",
        "slo_seconds": slo_seconds,
        "p50_seconds": _percentile(latencies, 0.5),
        "p95_seconds": _percentile(latencies, 0.95),
        "max_seconds": latencies[-1] if latencies else 0.0,
        "within_slo_rate": within_slo_count / len(results) if results else 1.0,
        "cases": results,
    }


_CROSS_PAPER_JUDGE_SYSTEM_PROMPT = """You are grading whether an AI assistant's answer \
genuinely synthesizes multiple source papers, not just restates one and ignores the \
rest. You will receive a JSON object with a "cases" array of {"index": int, "query": \
string, "answer": string, "rubric_points": [string, ...]}. Each rubric_point is a \
specific fact drawn from a DIFFERENT source paper that a good answer should engage with. \
For every rubric_point in every case, decide whether the answer meaningfully addresses \
it (a paraphrase counts; a generic non-answer, a refusal, or an unrelated stub message \
does not). Respond with a JSON object exactly of the shape {"verdicts": [{"index": int, \
"addressed": [bool, ...]}, ...]} — one entry per input case, "addressed" in the same \
order as that case's rubric_points, no other keys or text."""


def _llm_judge_cross_paper_scores(
    scorable_cases: list[dict[str, Any]], settings: Settings
) -> list[dict[str, Any]]:
    """One batched judge call scoring every scorable case's real answer against its
    rubric points. Raises on any transport/parsing problem — the caller marks the whole
    batch skipped rather than reporting a fabricated score. Mirrors
    `citation_grounding._llm_judge_verdicts`'s call shape (same chat deployment, same
    single-batched-call pattern), just with a per-case list of rubric points instead of
    one verdict per claim.
    """
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    payload_cases = [
        {
            "index": i,
            "query": case["query"],
            "answer": case["actual_answer"][:4000],
            "rubric_points": case["rubric_points"],
        }
        for i, case in enumerate(scorable_cases)
    ]
    # No `temperature` override — verified live that some chat deployments (newer
    # reasoning-style models) reject any value but their default with a 400
    # `unsupported_value` error, which would make every real judge call fail and
    # silently mark every case skipped instead of scored (see the module-level note
    # this finding prompted in citation_grounding.py).
    response = client.chat.completions.create(
        model=settings.azure_openai_chat_deployment,
        max_completion_tokens=1024,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _CROSS_PAPER_JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"cases": payload_cases})},
        ],
    )
    content = response.choices[0].message.content
    payload = json.loads(content)
    addressed_by_index = {
        int(v["index"]): [bool(a) for a in v["addressed"]] for v in payload["verdicts"]
    }

    judgments = []
    for i, case in enumerate(scorable_cases):
        addressed = addressed_by_index[i]
        coverage = sum(addressed) / len(addressed) if addressed else 0.0
        judgments.append(
            {
                "points_addressed": addressed,
                "coverage": coverage,
                # Full coverage required to "pass": the metric exists to catch an
                # answer that engages with only one of the named papers, which a >=50%
                # threshold on a 2-point rubric would let straight through.
                "passed": coverage >= case.get("min_coverage", 1.0),
            }
        )
    return judgments


def evaluate_cross_paper_reasoning(
    cases: list[dict[str, Any]], query_fn: QueryFn, settings: Settings
) -> dict[str, Any]:
    """LLM-judge rubric score for genuine cross-paper synthesis — the one metric in this
    harness that needs a real generation call plus a real LLM-judge call, not a
    deterministic offline check (see `app/eval/__init__.py` and `GAP_ANALYSIS.md` for why
    this was the harness's last named gap). Each case names >=2 source-paper-specific
    facts a good answer must actually engage with, not just mention one paper and drop
    the rest.

    Every case is skipped, not failed, whenever the actual response wasn't a genuine
    `full_ai` answer (`skip_reason: "not_full_ai"` — Azure OpenAI unconfigured, or the
    request's AI-permission was denied by the separate cost-control gate,
    specs/003-auth0-access-tier) — there is no free-text prose to judge against an
    offline stub message, and an Azure-unconfigured environment (the documented
    zero-API-keys default) must not be scored as 0% reasoning quality. A judge-call
    failure (timeout, malformed response) marks every otherwise-scorable case skipped
    too (`skip_reason: "judge_call_failed"`), for the same reason citation-grounding
    falls back rather than fabricating a verdict it never computed — except here there
    is no deterministic offline substitute for free-text judgment, so "skipped" is the
    only honest outcome. The two reasons are distinguished in the report specifically
    because they were once conflated during this feature's own development: a live
    judge-call failure (see `_llm_judge_cross_paper_scores`'s `temperature` note) looked
    identical to "Azure isn't configured" until the `actual_answer` field was inspected
    directly.
    """
    results: list[dict[str, Any]] = []
    scorable: list[dict[str, Any]] = []
    for case in cases:
        response = query_fn(case["query"])
        if response.get("answer_mode") != "full_ai":
            results.append({**case, "skipped": True, "skip_reason": "not_full_ai"})
            continue
        results.append({**case, "skipped": False, "actual_answer": response.get("answer", "")})
        scorable.append(results[-1])

    if scorable:
        try:
            judgments = _llm_judge_cross_paper_scores(scorable, settings)
        except Exception:  # noqa: BLE001 - skip rather than fabricate a score
            judgments = None
        if judgments is None:
            for case in scorable:
                case["skipped"] = True
                case["skip_reason"] = "judge_call_failed"
            scorable = []
        else:
            for case, judgment in zip(scorable, judgments, strict=True):
                case.update(judgment)

    scored_count = len(scorable)
    return {
        "metric": "cross_paper_reasoning_quality",
        "pass_rate": (sum(1 for c in scorable if c["passed"]) / scored_count)
        if scored_count
        else None,
        "average_rubric_coverage": (sum(c["coverage"] for c in scorable) / scored_count)
        if scored_count
        else None,
        "scored_count": scored_count,
        "skipped_count": len(results) - scored_count,
        "cases": results,
    }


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
    latency_cases: list[dict[str, Any]] | None = None,
    cross_paper_cases: list[dict[str, Any]] | None = None,
    latency_slo_seconds: float = 8.0,
) -> dict[str, Any]:
    """Assemble every scorer's output into one report — the shape `scripts/run_eval.py`
    prints and writes to disk. `latency_cases`/`cross_paper_cases` are optional (default
    to dataset.py's `LATENCY_CASES`/`CROSS_PAPER_REASONING_CASES` when omitted) so
    existing callers that only pass the original six keyword arguments keep working
    unchanged.
    """
    from app.eval.dataset import CROSS_PAPER_REASONING_CASES, LATENCY_CASES

    return {
        "answer_mode": "full_ai" if settings.has_azure_openai else "fallback",
        "routing": evaluate_routing(routing_cases, settings),
        "sql_answers": evaluate_sql_answers(sql_cases, query_fn),
        "retrieval": evaluate_retrieval(retrieval_cases, query_fn),
        "citation_grounding": evaluate_citation_grounding(grounding_cases),
        "numeric_fidelity": evaluate_numeric_fidelity(numeric_cases),
        "hallucinated_source": evaluate_hallucinated_source(hallucinated_cases),
        "latency": evaluate_latency(
            latency_cases if latency_cases is not None else LATENCY_CASES,
            query_fn,
            slo_seconds=latency_slo_seconds,
        ),
        "cross_paper_reasoning": evaluate_cross_paper_reasoning(
            cross_paper_cases if cross_paper_cases is not None else CROSS_PAPER_REASONING_CASES,
            query_fn,
            settings,
        ),
    }
