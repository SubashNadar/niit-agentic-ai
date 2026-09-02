"""
Query service for executing RAG queries with error handling.

TODO: Complete the implementation of query_with_error_handling() and evaluate_response() functions.
These functions handle query execution, error handling, and response evaluation in the RAG pipeline.
"""

# TODO: Import necessary modules
# Verify these imports are correct for your implementation:
from typing import Dict, Any
from datetime import datetime
from langchain_core.runnables import Runnable
from ..config import logger


def query_with_error_handling(
    rag_chain: Runnable, 
    retriever: Any, 
    query: str
) -> Dict[str, Any]:
    """
    Execute query with comprehensive error handling and validation.
    
    This function orchestrates the RAG query pipeline: validates input, retrieves documents,
    executes the RAG chain, validates the response, and analyzes quality metrics.
    
    Args:
        rag_chain: The LCEL chain that combines retriever, prompt, and LLM
        retriever: The retriever for fetching source documents from vectorstore
        query: User question string
        
    Returns:
        Dictionary containing:
        - query: Original query string
        - timestamp: ISO format timestamp
        - status: "success", "failed", or "unknown"
        - answer: Generated answer (if successful)
        - retrieved_chunks: Number of chunks retrieved
        - sources: List of source documents with metadata
        - quality_metrics: Dictionary with quality indicators
        - error: Error message (if failed)
        
    Hints:
        1. Initialize result dictionary with query, timestamp, and status
        2. Wrap the entire logic in try-except for error handling
        3. Validate input query (minimum 3 characters, not empty)
        4. If validation fails, set status to "failed" and return early
        5. Invoke retriever to get relevant documents
        6. Extract source information from retrieved documents (source, chunk_id, content preview)
        7. Invoke the RAG chain to get the answer
        8. Validate the response is not empty
        9. If response is empty, set status to "failed" and return
        10. Set answer and status to "success"
        11. Calculate quality metrics (has_answer, cited_sources, graceful_failure, contact_provided)
        12. In except block, set error details
    """
    result: Dict[str, Any] = {
        "query": query,
        "timestamp": datetime.now().isoformat(),
        "status": "unknown",
    }

    try:
        if not query or len(query.strip()) < 3:
            result["status"] = "failed"
            result["error"] = "Query must be at least 3 characters long"
            return result

        retrieved_docs = retriever.invoke(query)
        result["retrieved_chunks"] = len(retrieved_docs)

        result["sources"] = [
            {
                "source": doc.metadata.get('source', 'Unknown'),
                "chunk_id": doc.metadata.get('chunk_id', 'N/A'),
                "content_preview": doc.page_content[:200] + "...",
            }
            for doc in retrieved_docs
        ]

        response = rag_chain.invoke(query)

        if not response or not response.strip():
            result["status"] = "failed"
            result["error"] = "RAG chain returned an empty response"
            return result

        result["answer"] = response
        result["status"] = "success"

        response_lower = response.lower()
        result["quality_metrics"] = {
            "has_answer": len(response) > 0,
            "cited_sources": "Source" in response,
            "graceful_failure": "don't have enough information" in response_lower,
            "contact_provided": "support@automind.com" in response_lower or "1-800-auto-mind" in response_lower,
        }

        return result

    except Exception as e:
        logger.error(f"Query execution failed: {e}", exc_info=True)
        result["status"] = "failed"
        result["error"] = str(e)
        result["error_type"] = type(e).__name__
        return result


def evaluate_response(result: Dict[str, Any]) -> None:
    """
    Evaluate and display response quality metrics.
    
    This function logs comprehensive evaluation metrics for the query result,
    including status, retrieved chunks, quality indicators, and source information.
    
    Args:
        result: Query result dictionary from query_with_error_handling()
    """
    logger.info(f"Query: {result.get('query')}")
    logger.info(f"Status: {result.get('status')}")
    logger.info(f"Retrieved chunks: {result.get('retrieved_chunks', 0)}")

    if result.get("status") == "success":
        quality_metrics = result.get("quality_metrics", {})
        logger.info(f"Quality metrics: {quality_metrics}")
        for source in result.get("sources", []):
            logger.info(f"  Source: {source.get('source')} (Chunk ID: {source.get('chunk_id')})")
    else:
        logger.warning(f"Error: {result.get('error')} ({result.get('error_type', 'N/A')})")

