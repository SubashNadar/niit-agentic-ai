"""DB-free: relevance-floor + per-paper diversity cap guardrail (STRATEGY.md §5.3-5.4)."""

import uuid

from app.db.models.chunk import Chunk, NodeType
from app.services.guardrails.relevance_floor import apply_relevance_floor


def _chunk(paper_id: int) -> Chunk:
    return Chunk(chunk_id=uuid.uuid4(), paper_id=paper_id, node_type=NodeType.ABSTRACT, content="x")


def test_drops_chunks_below_floor() -> None:
    scored = [(_chunk(1), 0.9), (_chunk(1), 0.1)]
    kept, result = apply_relevance_floor(scored, floor=0.35)
    assert len(kept) == 1
    assert result.passed


def test_enforces_per_paper_diversity_cap() -> None:
    scored = [(_chunk(1), 0.9) for _ in range(5)]
    kept, _result = apply_relevance_floor(scored, floor=0.0, per_paper_cap=3)
    assert len(kept) == 3


def test_empty_input_passes_trivially() -> None:
    kept, result = apply_relevance_floor([], floor=0.35)
    assert kept == []
    assert result.passed
