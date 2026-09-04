"""DB-free: `run_post_generation_guardrails` (STRATEGY.md §5 + §7 orchestration).

Regression coverage for a real bug: the schema guardrail's candidate response dict was
missing the required `answer_mode` field (app/schemas/query.py's `QueryResponse` has no
default for it), so `validate_response_schema` failed on *every* call regardless of
answer quality — silently capping `final_confidence` at 0.75 for every RAG/HYBRID answer
in the app. Nothing caught it because no test asserted an actual `final_confidence` value
from a real pipeline run before this file.
"""

from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.pipeline import run_post_generation_guardrails


def test_clean_answer_with_no_citations_gets_full_confidence() -> None:
    _citations, result = run_post_generation_guardrails(
        "No relevant context was retrieved for this query.", [], set(), "RAG"
    )

    failures = [r.name for r in result.results if not r.passed]
    assert result.final_confidence == 1.0, f"unexpected guardrail failures: {failures}"
    assert not result.escalate


def test_clean_answer_with_grounded_citation_gets_full_confidence() -> None:
    draft = CitationDraft(
        claim="The model achieves 92% accuracy.",
        node_id="n1",
        paper_id=1,
        source_text="In our experiments the model achieves 92% accuracy on the benchmark.",
    )

    _citations, result = run_post_generation_guardrails(
        "The model achieves 92% accuracy.", [draft], {1}, "RAG"
    )

    failures = [r.name for r in result.results if not r.passed]
    assert result.final_confidence == 1.0, f"unexpected guardrail failures: {failures}"
    assert not result.escalate


def test_hallucinated_source_penalizes_confidence_and_escalates() -> None:
    draft = CitationDraft(
        claim="The model achieves 92% accuracy.",
        node_id="n1",
        paper_id=99,  # not in retrieved_paper_ids below
        source_text="In our experiments the model achieves 92% accuracy on the benchmark.",
    )

    _citations, result = run_post_generation_guardrails(
        "The model achieves 92% accuracy.", [draft], {1}, "RAG"
    )

    assert result.final_confidence == 0.75
    assert result.escalate
