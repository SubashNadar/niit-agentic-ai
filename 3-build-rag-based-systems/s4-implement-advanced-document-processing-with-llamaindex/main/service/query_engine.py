"""
Query Engine Module
Handles query engine creation from vector index.

This module provides:
- Query engine creation from vector index with configurable similarity search
- Support for metadata filtering for targeted diet information retrieval
"""

import logging

logger = logging.getLogger(__name__)


def create_query_engine(index, llm, similarity_top_k=2, filters=None):
    """
    Create Query Engine from index.
    
    Args:
        index: VectorStoreIndex
        llm: Azure OpenAI LLM
        similarity_top_k: Number of top similar nodes to retrieve (default: 2)
        filters: Optional MetadataFilters object for diet-specific filtering
        
    Returns:
        QueryEngine: The created query engine
    """
    logger.info("Creating query engine...")
    
    return index.as_query_engine(
        llm=llm,
        similarity_top_k=similarity_top_k,
        filters=filters,
    )

