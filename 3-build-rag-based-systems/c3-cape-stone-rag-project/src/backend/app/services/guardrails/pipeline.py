"""Orchestrates the guardrail pipeline end to end (STRATEGY.md §5 + §7).

Two entry points, matching the two stages guardrails apply to:
- `filter_relevant_chunks`: retrieval-stage (relevance-floor + per-paper diversity cap),
  applied to the fused RRF results before they ever reach the generator.
- `run_post_generation_guardrails`: generation-stage (schema, hallucinated-source,
  numeric-fidelity, citation-grounding), applied unconditionally to every generated
  answer per constitution.md Principle II — never skipped for latency.

MVP simplification, documented rather than hidden: STRATEGY.md §5.11 calls for one
regeneration attempt before escalating. Actually re-running generation costs a second
live LLM call (real latency/cost, and a second offline-stub pass wouldn't change the
guardrail outcome anyway since claims are deterministically derived from the same
retrieved chunks). The MVP pipeline escalates immediately on a generation-stage guardrail
failure instead of retrying — the escalation trigger and handoff-packet behavior STRATEGY
actually cares about is fully implemented; only the intermediate retry is skipped.
"""

from app.config import Settings
from app.core import observability
from app.db.models.chunk import Chunk
from app.db.models.guard import Guard, GuardBehavior
from app.schemas.guardrail import GuardrailResult, PipelineResult
from app.schemas.query import Citation
from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.citation_grounding import verify_citations
from app.services.guardrails.custom_guard import evaluate_guards
from app.services.guardrails.hallucinated_source import check_hallucinated_source
from app.services.guardrails.numeric_fidelity import check_numeric_fidelity
from app.services.guardrails.relevance_floor import apply_relevance_floor
from app.services.guardrails.schema_guardrail import validate_response_schema


def filter_relevant_chunks(
    query: str, scored_chunks: list[tuple[Chunk, float]], floor: float
) -> tuple[list[Chunk], GuardrailResult]:
    return apply_relevance_floor(query, scored_chunks, floor)


def run_post_generation_guardrails(
    answer: str,
    citation_drafts: list[CitationDraft],
    retrieved_paper_ids: set[int],
    route_used: str,
    settings: Settings | None = None,
    guards: list[Guard] | None = None,
) -> tuple[list[Citation], PipelineResult]:
    verified_citations = verify_citations(citation_drafts, settings)

    hallucinated_result = check_hallucinated_source(citation_drafts, retrieved_paper_ids)
    numeric_result = check_numeric_fidelity(citation_drafts)

    unverified_count = sum(1 for c in verified_citations if c.status.value == "unverified")
    grounding_passed = citation_drafts == [] or unverified_count < len(citation_drafts)
    grounding_result = GuardrailResult(
        name="citation_grounding",
        passed=grounding_passed,
        detail=f"{unverified_count}/{len(citation_drafts)} citations unverified",
    )

    if settings is not None and citation_drafts:
        # Faithfulness reported to Langfuse *is* this guardrail's own result — never a
        # second, Langfuse-judge-derived definition (constitution.md Principle VIII).
        observability.score_faithfulness(
            settings,
            (len(citation_drafts) - unverified_count) / len(citation_drafts),
            comment=f"{unverified_count}/{len(citation_drafts)} citations unverified",
        )

    candidate_response = {
        "answer": answer,
        "citations": [c.model_dump() for c in verified_citations],
        "confidence": 1.0,  # placeholder for schema validation shape-only check
        "route_used": route_used,
        "sources": [],
        "answer_mode": "fallback",  # placeholder — required field, real value is caller-side
    }
    schema_result = validate_response_schema(candidate_response)

    # specs/004-graphite-workspace-redesign: user-created Guards evaluate in addition to
    # (never instead of) the four built-in guardrails above. A failing "refuse" Guard
    # escalates exactly like a failing built-in guardrail; a failing "warn" Guard is
    # still reported in `results` (so the frontend can show it) but does not itself
    # force escalation (constitution Principle IX's data belongs to Guard.behavior, not
    # a hidden default).
    guards = guards or []
    guard_results = evaluate_guards(answer, guards, settings) if settings is not None else []
    guard_refuse_failed = any(
        not result.passed and guard.behavior == GuardBehavior.refuse
        for guard, result in zip(guards, guard_results, strict=True)
    )

    results = [schema_result, hallucinated_result, numeric_result, grounding_result, *guard_results]
    escalate = (
        any(not r.passed for r in (hallucinated_result, numeric_result, grounding_result))
        or guard_refuse_failed
    )

    # Final confidence: 1.0 minus a penalty per failed guardrail, floored at 0.
    penalty = 0.25 * sum(1 for r in results if not r.passed)
    final_confidence = max(0.0, 1.0 - penalty)

    return verified_citations, PipelineResult(
        results=results, escalate=escalate, final_confidence=final_confidence
    )
