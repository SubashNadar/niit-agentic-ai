"""Relevance-floor guardrail (STRATEGY.md §5.3): drop retrieved chunks whose fused RRF
score is below a fixed threshold so low-relevance chunks never pad the context window
and dilute/mislead generation. Also enforces the per-paper diversity cap (§5.4) so one
dominant paper can't crowd out cross-paper comparison.
"""

from collections import defaultdict

from app.db.models.chunk import Chunk
from app.schemas.guardrail import GuardrailResult

DEFAULT_PER_PAPER_CAP = 3


def apply_relevance_floor(
    scored_chunks: list[tuple[Chunk, float]],
    floor: float,
    per_paper_cap: int = DEFAULT_PER_PAPER_CAP,
) -> tuple[list[Chunk], GuardrailResult]:
    kept: list[Chunk] = []
    per_paper_count: dict[int, int] = defaultdict(int)
    dropped_low_score = 0
    dropped_over_cap = 0

    for chunk, score in scored_chunks:
        if score < floor:
            dropped_low_score += 1
            continue
        if per_paper_count[chunk.paper_id] >= per_paper_cap:
            dropped_over_cap += 1
            continue
        kept.append(chunk)
        per_paper_count[chunk.paper_id] += 1

    detail = (
        f"kept={len(kept)} dropped_low_score={dropped_low_score} "
        f"dropped_over_cap={dropped_over_cap}"
    )
    # This guardrail "fails" only in the sense of flagging nothing survived — otherwise
    # it always "passes" since dropping chunks is its normal, successful operation.
    passed = len(kept) > 0 or len(scored_chunks) == 0
    return kept, GuardrailResult(name="relevance_floor", passed=passed, detail=detail)
