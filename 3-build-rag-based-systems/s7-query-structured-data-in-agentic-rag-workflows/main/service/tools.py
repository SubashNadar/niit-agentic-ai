"""
Tools Module - Provides SQL and Vector tools for the healthcare analytics agentic RAG system
"""
import os
import logging

from llama_index.core import Document, StorageContext, VectorStoreIndex, Settings
from llama_index.core.query_engine import NLSQLTableQueryEngine
from llama_index.core.tools import QueryEngineTool
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.ingestion import IngestionPipeline
from llama_index.embeddings.azure_openai import AzureOpenAIEmbedding

from .sql_database import get_sql_database
from .ingestion_service import DocumentIngestionPipeline

# Configure logging
logger = logging.getLogger(__name__)



def get_vector_tool():
    """
    Create a QueryEngineTool for querying policy documents stored in pgvector.
    
    Returns:
        QueryEngineTool configured for vector document search
    
    """
    logger.info("Creating vector tool...")

    if Settings._embed_model is None:
        embed_model = AzureOpenAIEmbedding(
            model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            deployment_name=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        )
        Settings.embed_model = embed_model

    table_name = os.getenv("DB_TABLE_NAME", "policy_document_embeddings")
    vector_index = DocumentIngestionPipeline.load_from_db(table_name=table_name)

    if vector_index is None:
        raise RuntimeError(
            "No vector index found. Please ingest documents first using /api/documents/upload."
        )

    query_engine = vector_index.as_query_engine()

    return QueryEngineTool.from_defaults(
        query_engine=query_engine,
        name="policy_documents",
        description=(
            "Contains healthcare policy documents, quality metrics targets, patient safety "
            "protocols, capacity management guidelines, and regulatory compliance information. "
            "Use this tool for questions about targets, benchmarks, protocols, guidelines, or "
            "policy information."
        ),
    )


def get_sql_tool():
    """
    Create a QueryEngineTool for querying the hospital operations SQL database.
    
    Returns:
        QueryEngineTool configured for SQL database queries
    
    """
    logger.info("Creating SQL tool...")

    sql_database = get_sql_database()

    query_engine = NLSQLTableQueryEngine(
        sql_database,
        tables=["patients", "department_capacity"],
        verbose=True,
    )

    return QueryEngineTool.from_defaults(
        query_engine=query_engine,
        name="hospital_database",
        description=(
            "Contains patient admission data, discharge information, readmission rates, "
            "department capacity metrics, bed utilization rates, and operational statistics. "
            "Use this tool for questions about actual patient counts, utilization rates, "
            "readmission statistics, or any quantitative operational metrics."
        ),
    )


# ----- Public API: Document Ingestion -----

def add_documents(documents: list[Document]) -> dict:
    """
    Ingest documents into the pgvector-backed vector store.
    
    This function:
    1. Initializes Azure OpenAI embeddings
    2. Chunks documents into nodes
    3. Stores embeddings in PostgreSQL using pgvector
    
    Args:
        documents: List of Document objects to ingest
        
    Returns:
        dict with keys: documents_count, nodes_count, table_name
    """
    logger.info(f"=== add_documents called with {len(documents)} document(s) ===")
    
    if not documents:
        logger.warning("No documents provided, returning early")
        return {"documents_count": 0, "nodes_count": 0, "table_name": None}

    # Initialize Azure embeddings if not already set
    if Settings._embed_model is None:
        logger.info("Initializing Azure OpenAI embeddings...")
        embed_model = AzureOpenAIEmbedding(
            model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            deployment_name=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        )
        Settings.embed_model = embed_model
    
    # Chunk the documents
    logger.info("Chunking documents...")
    text_splitter = SentenceSplitter(chunk_size=512, chunk_overlap=50)
    pipeline = IngestionPipeline(transformations=[text_splitter])
    nodes = pipeline.run(documents=documents)
    logger.info(f"✓ Chunked {len(documents)} document(s) into {len(nodes)} node(s)")
    
    # Use DocumentIngestionPipeline's vector store
    table_name = os.getenv("DB_TABLE_NAME", "policy_document_embeddings")
    logger.info(f"Storing embeddings in table: {table_name}")
    
    ingestion_pipeline = DocumentIngestionPipeline(table_name=table_name)
    vector_store = ingestion_pipeline._get_vector_store()
    
    # Create index and persist to PostgreSQL
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    VectorStoreIndex(nodes=nodes, storage_context=storage_context)
    
    logger.info(f"✓ Documents ingested successfully into table: {table_name}")
    
    return {
        "documents_count": len(documents),
        "nodes_count": len(nodes),
        "table_name": table_name
    }
