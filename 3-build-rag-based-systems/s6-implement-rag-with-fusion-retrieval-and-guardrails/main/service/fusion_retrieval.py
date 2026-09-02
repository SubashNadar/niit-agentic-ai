from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.retrievers import QueryFusionRetriever
from llama_index.retrievers.bm25 import BM25Retriever
from llama_index.vector_stores.postgres import PGVectorStore

import time


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    score: Optional[float]
    source: Optional[str]


class FusionRetrievalService:
    """BM25 + Vector + RRF fusion retriever over a Postgres/pgvector table."""

    logger = logging.getLogger(__name__)

    def __init__(
        self,
        *,
        vector_store: PGVectorStore,
        table_name: str,
        similarity_top_k: int = 5,
        num_queries: int = 1,
        mode: str = "reciprocal_rerank",
        use_async: bool = False,
    ) -> None:
        self.vector_store = vector_store
        self.table_name = table_name
        self.similarity_top_k = similarity_top_k
        self.num_queries = num_queries
        self.mode = mode
        self.use_async = use_async

        t0 = time.perf_counter()
        self._init_retrievers()
        self.logger.info(
            "fusion.init done ms=%.1f table=%s top_k=%d mode=%s",
            (time.perf_counter() - t0) * 1000,
            self.table_name,
            self.similarity_top_k,
            self.mode,
        )

    def _init_retrievers(self) -> None:
        storage_context = StorageContext.from_defaults(vector_store=self.vector_store)

        self.index = VectorStoreIndex.from_vector_store(
            vector_store=self.vector_store,
            storage_context=storage_context,
        )

        self.vector_retriever = self.index.as_retriever(similarity_top_k=self.similarity_top_k)

        try:
            from llama_index.core.vector_stores import MetadataFilters

            all_nodes = self.vector_store.get_nodes(filters=MetadataFilters(filters=[]))
        except Exception:
            self.logger.warning("fusion.init bm25_load_failed, falling back to vector-only retrieval")
            all_nodes = None

        retrievers = [self.vector_retriever]
        if all_nodes:
            self.bm25_retriever = BM25Retriever.from_defaults(
                nodes=all_nodes,
                similarity_top_k=min(self.similarity_top_k, max(1, len(all_nodes))),
            )
            retrievers.append(self.bm25_retriever)
        else:
            self.bm25_retriever = None

        self.fusion_retriever = QueryFusionRetriever(
            retrievers=retrievers,
            similarity_top_k=self.similarity_top_k,
            num_queries=self.num_queries,
            mode=self.mode,
            use_async=self.use_async,
        )

        self.query_engine = RetrieverQueryEngine.from_args(retriever=self.fusion_retriever)

    def query(self, query_text: str) -> str:
        response = self.query_engine.query(query_text)
        return str(response)

    def retrieve(self, query_text: str) -> List[RetrievedChunk]:
        nodes = self.fusion_retriever.retrieve(query_text)

        out: List[RetrievedChunk] = []
        for n in nodes:
            score = getattr(n, "score", None)
            try:
                metadata = n.node.metadata
                src = metadata.get("filename") or metadata.get("source_path")
            except Exception:
                src = None
            out.append(RetrievedChunk(text=n.text, score=score, source=src))

        return out
