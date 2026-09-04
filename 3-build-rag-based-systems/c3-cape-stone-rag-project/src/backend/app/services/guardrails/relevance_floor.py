"""Relevance-floor guardrail (STRATEGY.md §5.3): drop retrieved chunks whose fused RRF
score is below a fixed threshold so low-relevance chunks never pad the context window
and dilute/mislead generation. Also enforces the per-paper diversity cap (§5.4) so one
dominant paper can't crowd out cross-paper comparison.

`score` here is RRF-fusion-then-rerank output, which is deliberately min-max normalized
so the *best available* candidate is always ~1.0 (vector_retriever.reciprocal_rank_fusion's
own docstring explains why: it keeps this floor comparable to a future cross-encoder rerank
score). That normalization has a real failure mode on a small candidate set: the top-ranked
chunk is *always* ~1.0 relative to whatever else was retrieved, even when nothing retrieved
is actually relevant to the query — e.g. a single uploaded paper's 2 chunks will "win" a
relevance-floor check for literally any query, including one entirely unrelated to the
paper's content, because there's nothing worse in the candidate set to be relatively bad
against. A bare `query` argument here lets this guardrail additionally check *absolute*
lexical overlap with the query, independent of how the rest of the candidate set scored —
catching exactly this "best of a bad lot" case a purely relative score can't.
"""

import re
from collections import defaultdict

from app.db.models.chunk import Chunk
from app.schemas.guardrail import GuardrailResult

DEFAULT_PER_PAPER_CAP = 3

# Below this fraction of shared query tokens, a chunk is treated as having no real
# lexical relationship to the query at all, regardless of its (possibly floor-clearing)
# relative RRF/rerank score. Deliberately low — this only needs to catch "shares
# essentially no vocabulary with the query," not act as a second, stricter floor.
MIN_QUERY_OVERLAP = 0.08

_WORD_RE = re.compile(r"[a-z0-9]+")

# Ordinary prose (any real paper abstract/chunk) contains these constantly, so leaving
# them in would let almost any query "match" almost any chunk on stopwords alone — e.g.
# "what is weather today" sharing only "is" with a chunk was enough to clear the ratio
# below before this list existed. Filtered from both sides of the overlap check.
_STOPWORDS = {
    "a", "an", "and", "any", "are", "as", "at", "be", "by", "can", "did", "do",
    "does", "for", "from", "had", "has", "have", "how", "in", "into", "is", "it", "its",
    "of", "on", "or", "our", "some", "that", "the", "their", "these", "this", "those",
    "to", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will",
    "with", "you", "your",
}


def _meaningful_tokens(text: str) -> set[str]:
    return {
        token
        for token in _WORD_RE.findall(text.lower())
        if token not in _STOPWORDS and len(token) > 2
    }


def _query_overlap_ratio(query: str, content: str) -> float:
    query_tokens = _meaningful_tokens(query)
    if not query_tokens:
        # Nothing left to compare against (e.g. an all-stopword or SQL-derived query) —
        # this check can't make a principled call either way, so don't drop.
        return 1.0
    content_tokens = _meaningful_tokens(content)
    return len(query_tokens & content_tokens) / len(query_tokens)


def apply_relevance_floor(
    query: str,
    scored_chunks: list[tuple[Chunk, float]],
    floor: float,
    per_paper_cap: int = DEFAULT_PER_PAPER_CAP,
) -> tuple[list[Chunk], GuardrailResult]:
    kept: list[Chunk] = []
    per_paper_count: dict[int, int] = defaultdict(int)
    dropped_low_score = 0
    dropped_no_overlap = 0
    dropped_over_cap = 0

    for chunk, score in scored_chunks:
        if score < floor:
            dropped_low_score += 1
            continue
        if _query_overlap_ratio(query, chunk.content) < MIN_QUERY_OVERLAP:
            dropped_no_overlap += 1
            continue
        if per_paper_count[chunk.paper_id] >= per_paper_cap:
            dropped_over_cap += 1
            continue
        kept.append(chunk)
        per_paper_count[chunk.paper_id] += 1

    detail = (
        f"kept={len(kept)} dropped_low_score={dropped_low_score} "
        f"dropped_no_overlap={dropped_no_overlap} dropped_over_cap={dropped_over_cap}"
    )
    # This guardrail "fails" only in the sense of flagging nothing survived — otherwise
    # it always "passes" since dropping chunks is its normal, successful operation.
    passed = len(kept) > 0 or len(scored_chunks) == 0
    return kept, GuardrailResult(name="relevance_floor", passed=passed, detail=detail)
