"""DB-free: hallucinated-source guardrail (STRATEGY.md §5.9)."""

from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.hallucinated_source import check_hallucinated_source


def test_passes_when_all_citations_in_retrieved_set() -> None:
    citations = [CitationDraft(claim="X happens.", node_id="n1", paper_id=2, source_text="X happens.")]
    result = check_hallucinated_source(citations, retrieved_paper_ids={1, 2, 3})
    assert result.passed


def test_fails_when_citation_paper_not_retrieved() -> None:
    citations = [CitationDraft(claim="X happens.", node_id="n1", paper_id=99, source_text="X happens.")]
    result = check_hallucinated_source(citations, retrieved_paper_ids={1, 2, 3})
    assert not result.passed
    assert "99" in result.detail
