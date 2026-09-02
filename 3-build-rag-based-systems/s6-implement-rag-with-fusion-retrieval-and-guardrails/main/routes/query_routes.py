from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from main.routes.ingestion_routes import get_active_service
import time


router = APIRouter(prefix="/api", tags=["query"])
logger = logging.getLogger(__name__)


class QueryRequest(BaseModel):
    query: str


class NodeResponse(BaseModel):
    text: str
    score: Optional[float] = None
    source: Optional[str] = None


class ValidationResults(BaseModel):
    input_allowed: bool
    input_block_reason: Optional[str] = None
    pii_detected: bool
    pii_summaries: List[str]
    output_sanitized: bool
    output_blocked: bool
    output_block_reason: Optional[str] = None


class QueryResponse(BaseModel):
    query: str
    answer: str
    retrieved_nodes: List[NodeResponse]
    validation_results: ValidationResults


@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    try:
        t0 = time.perf_counter()

        service = get_active_service()
        result = service.query(request.query)

        response = QueryResponse(
            query=result["query"],
            answer=result["answer"],
            retrieved_nodes=[
                NodeResponse(
                    text=node["text"],
                    score=node.get("score"),
                    source=node.get("source"),
                )
                for node in result["retrieved_nodes"]
            ],
            validation_results=ValidationResults(**result["validation_results"]),
        )

        logger.info("query.done ms=%.1f", (time.perf_counter() - t0) * 1000)
        return response

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")
