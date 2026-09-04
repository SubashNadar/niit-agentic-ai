"""DB-free tests for the second-stage retrieval reranker."""

import uuid

from app.config import Settings
from app.db.models.chunk import Chunk, NodeType
from app.services.retrieval.reranker import rerank_chunks


def _chunk(content: str, node_type: NodeType = NodeType.TEXT) -> Chunk:
    return Chunk(
        chunk_id=uuid.uuid4(),
        paper_id=1,
        node_type=node_type,
        content=content,
    )


def test_reranker_promotes_exact_table_match_over_higher_fused_score() -> None:
    weak = _chunk("Transformer efficiency survey with broad discussion of model speed.")
    table = _chunk(
        "Method\tLatency\tMemory\nLinear Attention\t31 ms\t0.8 GB",
        node_type=NodeType.TABLE,
    )

    reranked = rerank_chunks(
        "Which method has the lowest latency and memory usage?",
        [(weak, 1.0), (table, 0.82)],
    )

    assert reranked[0][0] == table
    assert reranked[0][1] == 1.0


def test_reranker_respects_top_n() -> None:
    chunks = [(_chunk(f"chunk {i} attention latency memory"), 1.0 - i * 0.01) for i in range(5)]

    reranked = rerank_chunks("attention latency memory", chunks, top_n=3)

    assert len(reranked) == 3


def test_model_reranker_promotes_api_top_result(monkeypatch) -> None:
    first = _chunk("general transformer efficiency overview")
    second = _chunk("exact latency memory comparison")

    def fake_scores(query: str, documents: list[str], settings: Settings) -> list[float]:
        assert query == "lowest latency memory"
        assert len(documents) == 2
        return [0.1, 0.9]

    monkeypatch.setattr("app.services.retrieval.reranker._cohere_rerank_scores", fake_scores)

    reranked = rerank_chunks(
        "lowest latency memory",
        [(first, 1.0), (second, 0.5)],
        Settings(reranker_provider="cohere", reranker_api_key="test-key"),
    )

    assert reranked[0][0] == second
    assert reranked[0][1] == 1.0


def test_model_reranker_falls_back_when_provider_fails(monkeypatch) -> None:
    first = _chunk("general transformer efficiency overview")
    second = _chunk("Method\tLatency\tMemory\nLinear Attention\t31 ms\t0.8 GB", NodeType.TABLE)

    def broken_scores(query: str, documents: list[str], settings: Settings) -> list[float]:
        raise KeyError("bad response")

    monkeypatch.setattr("app.services.retrieval.reranker._cohere_rerank_scores", broken_scores)

    reranked = rerank_chunks(
        "lowest latency and memory usage",
        [(first, 1.0), (second, 0.8)],
        Settings(reranker_provider="cohere", reranker_api_key="test-key"),
    )

    assert reranked[0][0] == second
