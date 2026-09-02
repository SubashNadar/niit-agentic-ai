"""
RAG Service Module
Provides shared services for API and CLI usage.

This module:
- Initializes Azure OpenAI configuration
- Manages vector index and query engine instances
- Provides singleton access to RAG components
"""

import os
import logging
from typing import Optional
from dotenv import load_dotenv
from llama_index.core import Settings, VectorStoreIndex, StorageContext
from llama_index.llms.azure_openai import AzureOpenAI
from llama_index.embeddings.azure_openai import AzureOpenAIEmbedding
from llama_index.vector_stores.postgres import PGVectorStore
from main.service.query_engine import create_query_engine as create_qe
from main.service.semantic_chunking import create_semantic_splitter, generate_nodes_from_documents

logger = logging.getLogger(__name__)

# Global instances
_index: Optional[VectorStoreIndex] = None
_llm = None
_embed_model = None


def initialize_services():
    """Initialize all services (LLM, embeddings, index)."""
    global _index, _llm, _embed_model
    
    if _index is not None:
        logger.info("Services already initialized, reusing existing instances")
        return
    
    load_dotenv()
    
    # Validate required environment variables
    required_vars = [
        'AZURE_OPENAI_ENDPOINT',
        'AZURE_OPENAI_API_KEY',
        'AZURE_OPENAI_LLM_DEPLOYMENT',
        'AZURE_OPENAI_EMBEDDING_DEPLOYMENT',
        'DB_USER',
        'DB_PASSWORD',
        'DB_HOST',
        'DB_PORT',
        'DB_NAME',
        'DB_TABLE_NAME'
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        error_msg = f"Missing required environment variables: {', '.join(missing_vars)}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info("✓ Environment variables validated")
    
    # Configure Azure OpenAI
    logger.info("Initializing Azure OpenAI services...")
    
    try:
        # Get environment variables with validation
        llm_deployment = os.getenv('AZURE_OPENAI_LLM_DEPLOYMENT')
        llm_api_key = os.getenv('AZURE_OPENAI_API_KEY')
        llm_endpoint = os.getenv('AZURE_OPENAI_ENDPOINT')
        
        if not all([llm_deployment, llm_api_key, llm_endpoint]):
            raise ValueError("Missing required Azure OpenAI LLM configuration")
        
        api_version = os.getenv('AZURE_OPENAI_API_VERSION', '2024-02-15-preview')

        _llm = AzureOpenAI(
            model=os.getenv('AZURE_OPENAI_LLM_MODEL', 'gpt-4o-mini'),
            deployment_name=llm_deployment,
            api_key=llm_api_key,
            azure_endpoint=llm_endpoint,
            api_version=api_version,
            temperature=1,
        )

        # Get embedding deployment name from environment variable
        embed_deployment = os.getenv('AZURE_OPENAI_EMBEDDING_DEPLOYMENT')

        # Validate embedding configuration
        if not all([embed_deployment, llm_api_key, llm_endpoint]):
            raise ValueError("Missing required Azure OpenAI Embedding configuration")

        _embed_model = AzureOpenAIEmbedding(
            model=os.getenv('AZURE_OPENAI_EMBEDDING_MODEL', 'text-embedding-3-small'),
            deployment_name=embed_deployment,
            api_key=llm_api_key,
            azure_endpoint=llm_endpoint,
            api_version=api_version,
        )
        
        # Verify objects were created successfully
        if _llm is None:
            raise ValueError("Failed to create LLM instance - AzureOpenAI returned None")
        if _embed_model is None:
            raise ValueError("Failed to create Embedding instance - AzureOpenAIEmbedding returned None")
        
        logger.debug(f"Created LLM instance: {type(_llm).__name__}")
        logger.debug(f"Created Embedding instance: {type(_embed_model).__name__}")
        
        try:
            Settings.llm = _llm
            Settings.embed_model = _embed_model
        except Exception as e:
            logger.warning(f"Failed to assign models to LlamaIndex Settings: {e}")
        
        logger.info(f"✓ LLM configured: {os.getenv('AZURE_OPENAI_LLM_MODEL', 'gpt-4o-mini')}")
        logger.info(f"✓ Embedding model configured: {os.getenv('AZURE_OPENAI_EMBEDDING_MODEL', 'text-embedding-3-small')}")
        
    except ValueError as ve:
        logger.error(f"Configuration error: {ve}")
        raise
    except Exception as e:
        logger.error(f"Failed to initialize Azure OpenAI services: {e}", exc_info=True)
        raise ValueError(f"Azure OpenAI initialization failed: {e}") from e
    
    # Load or create index
    _index = load_or_create_index(_embed_model)
    
    logger.info("✓ All services initialized successfully")


def load_or_create_index(embed_model) -> VectorStoreIndex:
    """Load existing index from PostgreSQL or create a new one."""
    logger.info("Loading or creating vector index...")
    
    vector_store = PGVectorStore.from_params(
        database=os.getenv('DB_NAME'),
        host=os.getenv('DB_HOST'),
        password=os.getenv('DB_PASSWORD'),
        port=os.getenv('DB_PORT'),
        user=os.getenv('DB_USER'),
        table_name=os.getenv('DB_TABLE_NAME'),
        embed_dim=1536,
    )

    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    try:
        index = VectorStoreIndex.from_vector_store(
            vector_store, embed_model=embed_model
        )
        logger.info("✓ Loaded existing vector index from PostgreSQL")
    except Exception as e:
        logger.info(f"No existing index found, creating a new one: {e}")
        index = VectorStoreIndex(
            nodes=[], storage_context=storage_context, embed_model=embed_model
        )

    return index


def get_index() -> VectorStoreIndex:
    """Get the vector index instance."""
    if _index is None:
        initialize_services()
    return _index


def get_query_engine(similarity_top_k: int = 2, filters=None):
    """
    Get a fresh query engine instance with specified similarity_top_k.
    
    Always creates a new query engine to ensure it uses the most up-to-date index.
    
    Args:
        similarity_top_k: Number of top similar nodes to retrieve
        filters: Optional MetadataFilters object for diet-specific filtering
        
    Returns:
        QueryEngine instance (freshly created)
    """
    if _index is None:
        initialize_services()
    
    # Always create fresh query engine - no caching
    return create_qe(_index, _llm, similarity_top_k=similarity_top_k, filters=filters)


def get_embed_model():
    """Get the embedding model instance."""
    if _embed_model is None:
        initialize_services()
    return _embed_model


def get_llm():
    """Get the LLM instance."""
    if _llm is None:
        initialize_services()
    return _llm


def add_documents_to_index(documents):
    """
    Add new documents to the existing index using semantic chunking.
    
    Args:
        documents: List of Document objects to add
        
    Returns:
        dict: Result message with number of documents indexed
    """
    global _index
    
    if _index is None:
        initialize_services()
    
    logger.info(f"Adding {len(documents)} document(s) to index with semantic chunking...")
    
    embed_model = get_embed_model()
    semantic_splitter = create_semantic_splitter(embed_model)
    nodes = generate_nodes_from_documents(semantic_splitter, documents)

    try:
        for node in nodes:
            _index.insert(node)
    except Exception as e:
        logger.error(f"Failed to insert node(s) into index: {e}", exc_info=True)
        raise

    return {"message": f"Successfully indexed {len(documents)} document(s)"}

