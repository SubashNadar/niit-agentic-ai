"""Second-stage retrieval reranking.

The architecture calls for a Phase-2 cross-encoder reranker after dense+sparse RRF. This
module provides the stable integration point now, with an offline deterministic scorer
that rewards exact query-token, phrase, number, and table matches. It keeps the app
offline-safe while making the ranking behavior closer to the intended rerank stage.
"""

from __future__ import annotations

import re
from collections import Counter

import httpx

from app.config import Settings
from app.db.models.chunk import Chunk, NodeType

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9._%+-]*", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN_RE.findall(text)]


def _bigrams(tokens: list[str]) -> set[str]:
    return {" ".join(pair) for pair in zip(tokens, tokens[1:], strict=False)}


def _normalized_overlap(query_counts: Counter[str], content_counts: Counter[str]) -> float:
    if not query_counts:
        return 0.0
    overlap = sum(min(count, content_counts.get(token, 0)) for token, count in query_counts.items())
    return overlap / sum(query_counts.values())


def _lexical_relevance(query: str, chunk: Chunk) -> float:
    query_tokens = _tokens(query)
    content_tokens = _tokens(chunk.content)
    if not query_tokens or not content_tokens:
        return 0.0

    query_counts = Counter(query_tokens)
    content_counts = Counter(content_tokens)
    token_overlap = _normalized_overlap(query_counts, content_counts)

    query_bigrams = _bigrams(query_tokens)
    content_bigrams = _bigrams(content_tokens)
    bigram_overlap = (
        len(query_bigrams & content_bigrams) / len(query_bigrams) if query_bigrams else 0.0
    )

    query_numbers = set(_NUMBER_RE.findall(query))
    content_numbers = set(_NUMBER_RE.findall(chunk.content))
    number_overlap = (
        len(query_numbers & content_numbers) / len(query_numbers) if query_numbers else 0.0
    )

    table_boost = 0.08 if chunk.node_type == NodeType.TABLE or "\t" in chunk.content else 0.0
    title_boost = (
        0.04 if chunk.section_title and chunk.section_title.lower() in query.lower() else 0.0
    )

    return min(
        1.0,
        0.62 * token_overlap
        + 0.22 * bigram_overlap
        + 0.12 * number_overlap
        + table_boost
        + title_boost,
    )


def _normalize_scores(scores: list[float]) -> list[float]:
    if not scores:
        return []
    max_score = max(scores)
    if max_score <= 0:
        return [0.0 for _ in scores]
    return [score / max_score for score in scores]


def _offline_rerank_chunks(
    query: str,
    scored_chunks: list[tuple[Chunk, float]],
    top_n: int = 8,
) -> list[tuple[Chunk, float]]:
    if not scored_chunks:
        return []

    reranked: list[tuple[Chunk, float, float, int]] = []
    for original_rank, (chunk, fused_score) in enumerate(scored_chunks, start=1):
        relevance = _lexical_relevance(query, chunk)
        # Keep RRF as the base signal, but let exact query/content alignment decide
        # close calls. This mirrors the role a true cross-encoder reranker will play.
        combined = 0.45 * fused_score + 0.55 * relevance
        reranked.append((chunk, combined, fused_score, original_rank))

    reranked.sort(key=lambda item: (item[1], item[2], -item[3]), reverse=True)
    selected = reranked[:top_n]
    max_score = selected[0][1] if selected else 0.0
    if max_score <= 0:
        return [(chunk, 0.0) for chunk, *_ in selected]
    return [(chunk, score / max_score) for chunk, score, *_ in selected]


def _cohere_rerank_scores(
    query: str,
    documents: list[str],
    settings: Settings,
) -> list[float]:
    response = httpx.post(
        "https://api.cohere.com/v2/rerank",
        headers={
            "Authorization": f"Bearer {settings.reranker_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.reranker_model,
            "query": query,
            "documents": documents,
            "top_n": len(documents),
        },
        timeout=settings.reranker_timeout_seconds,
    )
    response.raise_for_status()
    payload = response.json()
    scores_by_index = {
        int(item["index"]): float(item["relevance_score"]) for item in payload.get("results", [])
    }
    return [scores_by_index.get(index, 0.0) for index in range(len(documents))]


def _model_rerank_chunks(
    query: str,
    scored_chunks: list[tuple[Chunk, float]],
    settings: Settings,
    top_n: int,
) -> list[tuple[Chunk, float]]:
    documents = [chunk.content[:4000] for chunk, _score in scored_chunks]
    provider = (settings.reranker_provider or "").lower()
    if provider != "cohere":
        raise ValueError(f"unsupported reranker provider: {settings.reranker_provider}")

    model_scores = _normalize_scores(_cohere_rerank_scores(query, documents, settings))
    reranked: list[tuple[Chunk, float, float, int]] = []
    for original_rank, ((chunk, fused_score), model_score) in enumerate(
        zip(scored_chunks, model_scores, strict=False),
        start=1,
    ):
        combined = 0.25 * fused_score + 0.75 * model_score
        reranked.append((chunk, combined, fused_score, original_rank))

    reranked.sort(key=lambda item: (item[1], item[2], -item[3]), reverse=True)
    selected = reranked[:top_n]
    normalized = _normalize_scores([score for _chunk, score, _fused, _rank in selected])
    return [
        (chunk, score)
        for (chunk, _combined, _fused, _rank), score in zip(
            selected, normalized, strict=False
        )
    ]


def rerank_chunks(
    query: str,
    scored_chunks: list[tuple[Chunk, float]],
    settings: Settings | None = None,
    top_n: int = 8,
) -> list[tuple[Chunk, float]]:
    """Rerank fused candidates and return normalized scores in descending order.

    If a model-backed reranker is configured, use it. Any missing config, unsupported
    provider, timeout, or API error falls back to the deterministic scorer so retrieval
    never fails just because the optional reranker is unavailable.
    """
    if not scored_chunks:
        return []

    if settings and settings.has_model_reranker:
        try:
            return _model_rerank_chunks(query, scored_chunks, settings, top_n)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            pass

    return _offline_rerank_chunks(query, scored_chunks, top_n=top_n)
