from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from llama_index.vector_stores.postgres import PGVectorStore

from main.service.fusion_retrieval import FusionRetrievalService
from main.service.guardrails import GuardrailsValidator
import time


class RAGService:
    """RAG orchestration: input checks -> fusion retrieval -> output checks/redaction."""

    logger = logging.getLogger(__name__)

    def __init__(
        self,
        *,
        table_name: str,
        similarity_top_k: int = 5,
        validator: Optional[GuardrailsValidator] = None,
    ) -> None:
        self.table_name = table_name
        self.similarity_top_k = similarity_top_k

        vector_store = PGVectorStore.from_params(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "rag_db"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "postgres"),
            table_name=table_name,
            embed_dim=int(os.getenv("EMBED_DIM", "1536")),
        )

        self.retrieval_service = FusionRetrievalService(
            vector_store=vector_store,
            table_name=table_name,
            similarity_top_k=similarity_top_k,
            mode="reciprocal_rerank",
        )

        if validator is not None:
            self.validator = validator
        else:
            from main.app import get_validator

            self.validator = get_validator()

    def query(self, query_text: str) -> Dict[str, Any]:
        validation_results: Dict[str, Any] = {
            "input_allowed": True,
            "input_block_reason": None,
            "pii_detected": False,
            "pii_summaries": [],
            "output_sanitized": False,
            "output_blocked": False,
            "output_block_reason": None,
        }

        input_decision = self.validator.decide_input(query_text)
        if not input_decision.allowed:
            validation_results["input_allowed"] = False
            validation_results["input_block_reason"] = input_decision.reason
            return {
                "query": query_text,
                "answer": "",
                "retrieved_nodes": [],
                "validation_results": validation_results,
            }

        try:
            answer = self.retrieval_service.query(query_text)
            retrieved_chunks = self.retrieval_service.retrieve(query_text)
        except Exception as e:
            self.logger.exception("rag.query retrieval failed")
            return {
                "query": query_text,
                "answer": f"Unable to answer query: {e}",
                "retrieved_nodes": [],
                "validation_results": validation_results,
            }

        output_decision = self.validator.validate_and_sanitize_output(answer)
        validation_results["pii_detected"] = output_decision.pii_detected
        validation_results["pii_summaries"] = output_decision.pii_summaries
        validation_results["output_sanitized"] = output_decision.output_sanitized
        validation_results["output_blocked"] = output_decision.blocked
        validation_results["output_block_reason"] = output_decision.reason

        return {
            "query": query_text,
            "answer": output_decision.sanitized_text,
            "retrieved_nodes": [
                {
                    "text": chunk.text,
                    "score": chunk.score,
                    "source": chunk.source,
                }
                for chunk in retrieved_chunks
            ],
            "validation_results": validation_results,
        }
