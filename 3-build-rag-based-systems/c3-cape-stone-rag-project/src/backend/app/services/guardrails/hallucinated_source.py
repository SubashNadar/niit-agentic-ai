"""Hallucinated-source guardrail (STRATEGY.md §5.9): any paper referenced in the
answer's citations must exist in the actual retrieved set — reject on mismatch rather
than trusting the model's own citation formatting.
"""

from app.schemas.guardrail import GuardrailResult
from app.services.generation.synthesizer import CitationDraft


def check_hallucinated_source(
    citations: list[CitationDraft], retrieved_paper_ids: set[int]
) -> GuardrailResult:
    hallucinated = [c for c in citations if c.paper_id not in retrieved_paper_ids]
    if hallucinated:
        bad_ids = sorted({c.paper_id for c in hallucinated})
        return GuardrailResult(
            name="hallucinated_source",
            passed=False,
            detail=f"citation(s) reference paper_id(s) not in the retrieved set: {bad_ids}",
        )
    return GuardrailResult(name="hallucinated_source", passed=True)
