"""
RAG infrastructure setup: PostgreSQL/PgVector checks, Azure OpenAI embeddings,
PGVector store initialization, sample CRUD operations, and similarity search.
"""

import sys
import logging
import psycopg2
from pathlib import Path

# Add project root to Python path to allow imports when running script directly
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from langchain_core.documents import Document
from langchain_openai import AzureOpenAIEmbeddings
from langchain_postgres import PGVector

from main.sample_data import SAMPLE_SENTENCES
from main.config import setup_logging, load_config

logger = logging.getLogger(__name__)

# --------------------------
# Utilities
# --------------------------

def normalize_db_url(database_url: str) -> str:
    """Convert SQLAlchemy-style DB URL to psycopg2 compatible URL."""
    return (
        database_url.replace("postgresql+psycopg2://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


# --------------------------
# Step 1: Database and PgVector check
# --------------------------

def check_database_connection(database_url: str):
    """Test DB connection and ensure PgVector extension exists."""
    logger.info("=" * 80)
    logger.info("TESTING DATABASE CONNECTION")
    logger.info("=" * 80)

    try:
        conn = psycopg2.connect(normalize_db_url(database_url))
        with conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT version();")
                logger.info(f"PostgreSQL version: {cursor.fetchone()[0].split(',')[0]}")

                cursor.execute("SELECT * FROM pg_extension WHERE extname = 'vector';")
                if cursor.fetchone():
                    logger.info("PgVector extension already enabled ✅")
                else:
                    logger.warning("PgVector not found, enabling...")
                    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
                    logger.info("PgVector extension enabled successfully ✅")

        return True
    except Exception as e:
        logger.error(f"Database test failed ❌: {e}")
        return False


# --------------------------
# Step 2: Initialize Azure OpenAI embeddings
# --------------------------

def initialize_embeddings(config):
    """Initialize Azure OpenAI embeddings from config."""
    logger.info("=" * 80)
    logger.info("INITIALIZING AZURE OPENAI EMBEDDINGS")
    logger.info("=" * 80)

    if not config.get("azure_embedding_deployment"):
        raise ValueError("Missing Azure embedding deployment in configuration")

    embeddings = AzureOpenAIEmbeddings(
        azure_endpoint=config["azure_endpoint"],
        azure_deployment=config["azure_embedding_deployment"],
        api_key=config["azure_api_key"],
        api_version=config["api_version"],
    )
    logger.info("Azure OpenAI embeddings initialized successfully ✅")
    return embeddings


# --------------------------
# Step 3: Create PGVector store
# --------------------------

def create_vectorstore(config, embeddings):
    """Create a PGVector vectorstore connection."""
    logger.info("=" * 80)
    logger.info("CREATING PGVECTOR STORE")
    logger.info("=" * 80)

    try:
        vectorstore = PGVector(
            embeddings=embeddings,
            collection_name=config["collection_name"],
            connection=config["database_url"],
        )
        logger.info("PGVector store created successfully ✅")
        return vectorstore
    except Exception as e:
        logger.error(f"Vectorstore creation failed ❌: {e}")
        return None


# --------------------------
# Step 4: CRUD — create
# --------------------------

def insert_sample_data(vectorstore, sample_sentences):
    """
    Wrap plain-text sentences as Documents and insert them into the vectorstore.

    Args:
        vectorstore: The PGVector vectorstore instance
        sample_sentences: List of raw text strings to embed and store

    Returns:
        List of inserted document IDs
    """
    logger.info("=" * 80)
    logger.info("INSERTING SAMPLE DATA")
    logger.info("=" * 80)

    if not sample_sentences:
        logger.warning("No sample sentences provided, skipping insertion")
        return []

    try:
        documents = [
            Document(
                page_content=sentence,
                metadata={
                    "document": "Smart Auto Advisor Sample Data",
                    "section": "Automotive Knowledge Base",
                    "page": i + 1,
                    "id": f"doc_{i + 1}",
                },
            )
            for i, sentence in enumerate(sample_sentences)
        ]

        ids = vectorstore.add_documents(documents)

        logger.info(f"Inserted {len(ids)} document(s) ✅")
        for doc_id, doc in zip(ids, documents):
            logger.info(f"  - {doc_id}: {doc.metadata['id']}")

        return ids
    except Exception as e:
        logger.error(f"Sample data insertion failed ❌: {e}")
        return []


# --------------------------
# Step 4b: CRUD — read
# --------------------------

def read_all_embeddings(config):
    """
    Read all stored embeddings for the configured collection directly via SQL.

    Args:
        config: Configuration dict containing database_url and collection_name

    Returns:
        List of (id, document, metadata) tuples
    """
    logger.info("=" * 80)
    logger.info("READING ALL EMBEDDINGS")
    logger.info("=" * 80)

    try:
        conn = psycopg2.connect(normalize_db_url(config["database_url"]))
        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT e.uuid, e.document, e.cmetadata
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = %s
                    """,
                    (config["collection_name"],),
                )
                rows = cursor.fetchall()

        logger.info(f"Read {len(rows)} embedding(s) ✅")
        return rows
    except Exception as e:
        logger.error(f"Reading embeddings failed ❌: {e}")
        return []


# --------------------------
# Step 5: Similarity search
# --------------------------

def perform_similarity_search(vectorstore, query_text, top_k=3):
    """
    Perform similarity search with scores and log the results.

    Args:
        vectorstore: The PGVector vectorstore instance
        query_text: The search query
        top_k: Number of results to return
    """
    logger.info("=" * 80)
    logger.info(f"SIMILARITY SEARCH FOR: {query_text}")
    logger.info("=" * 80)

    try:
        results = vectorstore.similarity_search_with_score(query_text, k=top_k)

        if not results:
            logger.warning("No results found")
            return

        for rank, (doc, distance) in enumerate(results, start=1):
            similarity = 1 / (1 + distance)
            logger.info(
                f"Rank {rank} | distance={distance:.4f} | similarity={similarity:.4f}"
            )
            logger.info(f"  Content: {doc.page_content}")
            logger.info(f"  Metadata: {doc.metadata}")
    except Exception as e:
        logger.error(f"Similarity search failed ❌: {e}")


# --------------------------
# Main execution flow
# --------------------------

def main():
    setup_logging()
    config = load_config()

    if not check_database_connection(config["database_url"]):
        return

    embeddings = initialize_embeddings(config)
    vectorstore = create_vectorstore(config, embeddings)
    if vectorstore is None:
        return

    insert_sample_data(vectorstore, SAMPLE_SENTENCES)

    perform_similarity_search(vectorstore, "What are the features and pricing of the EcoSport Hybrid?")


if __name__ == "__main__":
    main()
