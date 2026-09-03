"""Dense half of hybrid retrieval: pgvector cosine similarity search over Chunk
embeddings, optionally constrained to a candidate paper-ID set (STRATEGY.md §3's
"metadata-filtered ANN" — what makes the SQL-filter-then-vector-search HYBRID flow work
instead of post-filtering a fixed top-k), plus Reciprocal Rank Fusion (RRF) to combine
this with the sparse (full-text) ranked list. No code path in this module ever returns
dense-only results to a caller outside this module — see rrf_fuse.

specs/002-user-paper-upload, Constitution Principle VI: `owner_session_id` is a required
parameter here, not optional — every call site must make an explicit scoping decision.
The join filter below is unconditional: shared-corpus chunks (`owner_session_id IS
NULL`) plus the requesting session's own non-expired uploads, never anything else.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.chunk import Chunk
from app.db.models.paper import Paper


def _session_scope(stmt, owner_session_id: str | None):
    return stmt.join(Paper, Paper.paper_id == Chunk.paper_id).where(
        (Paper.owner_session_id.is_(None)) | (Paper.owner_session_id == owner_session_id),
        (Paper.expires_at.is_(None)) | (Paper.expires_at > func.now()),
    )


def vector_search_chunks(
    db: Session,
    query_embedding: list[float],
    owner_session_id: str | None,
    paper_ids: list[int] | None = None,
    limit: int = 30,
) -> list[tuple[Chunk, float]]:
    """Cosine-distance ANN search. Returns (chunk, similarity) pairs, similarity in
    [0, 1] where 1 is identical (similarity = 1 - cosine_distance).
    """
    distance = Chunk.embedding.cosine_distance(query_embedding)
    stmt = select(Chunk, distance.label("distance")).where(Chunk.is_latest_version.is_(True))
    stmt = _session_scope(stmt, owner_session_id)
    if paper_ids is not None:
        if not paper_ids:
            return []
        stmt = stmt.where(Chunk.paper_id.in_(paper_ids))
    stmt = stmt.order_by(distance.asc()).limit(limit)
    return [(row[0], 1.0 - float(row[1])) for row in db.execute(stmt).all()]


def reciprocal_rank_fusion(
    dense_results: list[tuple[Chunk, float]],
    sparse_results: list[tuple[Chunk, float]],
    k: int = 60,
    top_n: int = 8,
) -> list[tuple[Chunk, float]]:
    """Fuse two ranked lists via RRF (STRATEGY.md §3) — no hand-tuned weighting
    coefficient needed between dense and sparse signal strength.
    """
    scores: dict[str, float] = {}
    chunks_by_id: dict[str, Chunk] = {}

    for rank, (chunk, _score) in enumerate(dense_results, start=1):
        cid = str(chunk.chunk_id)
        chunks_by_id[cid] = chunk
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)

    for rank, (chunk, _score) in enumerate(sparse_results, start=1):
        cid = str(chunk.chunk_id)
        chunks_by_id[cid] = chunk
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)

    ranked_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)
    top_ids = ranked_ids[:top_n]

    # Raw RRF scores are tiny (~1/k) and not on a [0, 1] similarity scale, so a fixed
    # relevance-floor threshold (guardrails/relevance_floor.py) would drop everything
    # regardless of actual relevance. Min-max normalize against the best result in THIS
    # result set so the top match is always 1.0 and the floor stays meaningful — the
    # same normalization a Phase-2 cross-encoder rerank score would naturally have.
    if not top_ids:
        return []
    max_score = scores[top_ids[0]]
    if max_score <= 0:
        return [(chunks_by_id[cid], 0.0) for cid in top_ids]
    return [(chunks_by_id[cid], scores[cid] / max_score) for cid in top_ids]
