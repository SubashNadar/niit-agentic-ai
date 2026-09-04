"""DB-free: relevance-floor + per-paper diversity cap guardrail (STRATEGY.md §5.3-5.4)."""

import uuid

from app.db.models.chunk import Chunk, NodeType
from app.services.guardrails.relevance_floor import apply_relevance_floor


def _chunk(paper_id: int, content: str = "x") -> Chunk:
    return Chunk(
        chunk_id=uuid.uuid4(), paper_id=paper_id, node_type=NodeType.ABSTRACT, content=content
    )


def test_drops_chunks_below_floor() -> None:
    scored = [(_chunk(1), 0.9), (_chunk(1), 0.1)]
    kept, result = apply_relevance_floor("x", scored, floor=0.35)
    assert len(kept) == 1
    assert result.passed


def test_enforces_per_paper_diversity_cap() -> None:
    scored = [(_chunk(1), 0.9) for _ in range(5)]
    kept, _result = apply_relevance_floor("x", scored, floor=0.0, per_paper_cap=3)
    assert len(kept) == 3


def test_empty_input_passes_trivially() -> None:
    kept, result = apply_relevance_floor("x", [], floor=0.35)
    assert kept == []
    assert result.passed


# Realistic prose, not a terse label list — real chunk content is full of stopwords
# ("is", "a", "the", ...), which is exactly what let the first version of this fix miss
# a live report of the same bug: "what is weather today" shared only the word "is" with
# real chunk prose, which was enough to clear an unfiltered overlap ratio.
_FLASH_ATTENTION_PROSE = (
    "FlashAttention is a fast and memory-efficient exact attention algorithm that "
    "reduces memory usage from quadratic to linear in sequence length, achieving a "
    "42 ms wall-clock speedup over standard implementations."
)


def test_drops_top_scoring_chunk_with_no_lexical_relationship_to_query() -> None:
    """Regression test: RRF fusion + rerank both min-max normalize scores so the
    *best available* candidate is always ~1.0 relative to the rest of a small candidate
    set — even when nothing retrieved actually relates to the query (e.g. a single
    uploaded paper's chunks "winning" a relevance-floor check for a completely
    unrelated question). This guardrail must catch that via absolute query/content
    overlap, not just the relative floor.
    """
    flash_attention_chunk = _chunk(1, content=_FLASH_ATTENTION_PROSE)
    # Only candidate in the corpus — still scores ~1.0 after RRF/rerank's relative
    # normalization, exactly like the screenshot that reported this bug.
    scored = [(flash_attention_chunk, 1.0)]

    for off_topic_query in ("What's the weather today?", "what is weather today?"):
        kept, result = apply_relevance_floor(off_topic_query, scored, floor=0.35)
        assert kept == [], off_topic_query
        assert "dropped_no_overlap=1" in result.detail, off_topic_query


def test_keeps_top_scoring_chunk_that_actually_relates_to_the_query() -> None:
    flash_attention_chunk = _chunk(1, content=_FLASH_ATTENTION_PROSE)
    scored = [(flash_attention_chunk, 1.0)]

    kept, result = apply_relevance_floor(
        "How does FlashAttention reduce memory usage?", scored, floor=0.35
    )

    assert len(kept) == 1
    assert result.passed
