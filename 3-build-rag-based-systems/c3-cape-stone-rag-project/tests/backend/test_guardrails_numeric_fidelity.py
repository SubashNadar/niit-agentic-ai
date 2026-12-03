"""DB-free: numeric-fidelity guardrail (STRATEGY.md §5.8)."""

from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.numeric_fidelity import check_numeric_fidelity


def test_passes_when_claim_number_present_in_source() -> None:
    citations = [
        CitationDraft(
            claim="The model has 175 billion parameters.",
            node_id="n1",
            paper_id=1,
            source_text="Our model has 175 billion parameters and was trained on...",
        )
    ]
    result = check_numeric_fidelity(citations)
    assert result.passed


def test_fails_when_claim_number_absent_from_source() -> None:
    citations = [
        CitationDraft(
            claim="The model achieves 99.9% accuracy.",
            node_id="n1",
            paper_id=1,
            source_text="Our model achieves strong performance on the benchmark.",
        )
    ]
    result = check_numeric_fidelity(citations)
    assert not result.passed


def test_passes_when_claim_has_no_numbers() -> None:
    citations = [
        CitationDraft(claim="The model uses attention.", node_id="n1", paper_id=1, source_text="The model uses attention mechanisms.")
    ]
    result = check_numeric_fidelity(citations)
    assert result.passed
