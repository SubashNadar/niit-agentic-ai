"""
Service module for managing vectorstore operations.
"""

import logging
from typing import List, Optional

from langchain_core.documents import Document
from langchain_openai import AzureOpenAIEmbeddings
from langchain_postgres import PGVector

from main.config import load_config

logger = logging.getLogger(__name__)


class VectorstoreService:
    """Service class for vectorstore operations."""
    
    def __init__(self):
        """Initialize the vectorstore service with embeddings and vectorstore."""
        self.config = load_config()
        self.embeddings = self._initialize_embeddings()
        self.vectorstore = self._initialize_vectorstore()
    
    def _initialize_embeddings(self):
        """Initialize Azure OpenAI embeddings."""
        try:
            embeddings = AzureOpenAIEmbeddings(
                azure_endpoint=self.config["azure_endpoint"],
                azure_deployment=self.config["azure_embedding_deployment"],
                api_key=self.config["azure_api_key"],
                api_version=self.config["api_version"],
            )
            logger.info("Azure OpenAI embeddings initialized successfully")
            return embeddings
        except Exception as e:
            logger.error(f"Failed to initialize embeddings: {e}")
            raise

    def _initialize_vectorstore(self):
        """Initialize PGVector store."""
        try:
            vectorstore = PGVector(
                embeddings=self.embeddings,
                collection_name=self.config["collection_name"],
                connection=self.config["database_url"],
            )
            logger.info("PGVector store initialized successfully")
            return vectorstore
        except Exception as e:
            logger.error(f"Failed to initialize vectorstore: {e}")
            raise

    def add_document(self, content: str, metadata: Optional[dict] = None) -> str:
        """
        Add a single document to the vectorstore.

        Args:
            content: The text content to add
            metadata: Optional metadata dictionary

        Returns:
            Document ID of the inserted document
        """
        try:
            document = Document(page_content=content, metadata=metadata or {})
            ids = self.vectorstore.add_documents([document])
            document_id = ids[0]
            logger.info(f"Document added successfully with id: {document_id}")
            return document_id
        except Exception as e:
            logger.error(f"Failed to add document: {e}")
            raise

    def add_documents(self, documents: List) -> List[str]:
        """
        Add multiple documents to the vectorstore.

        Args:
            documents: List of Document objects

        Returns:
            List of document IDs
        """
        try:
            ids = self.vectorstore.add_documents(documents)
            logger.info(f"Added {len(ids)} document(s) successfully")
            return ids
        except Exception as e:
            logger.error(f"Failed to add documents: {e}")
            raise

    def query(self, query_text: str, top_k: int = 1) -> List[dict]:
        """
        Query the vectorstore for similar documents.

        Args:
            query_text: The search query
            top_k: Number of results to return

        Returns:
            List of result dictionaries with content and metadata
        """
        try:
            results = self.vectorstore.similarity_search(query_text, k=top_k)
            return [
                {"content": doc.page_content, "metadata": doc.metadata}
                for doc in results
            ]
        except Exception as e:
            logger.error(f"Query failed: {e}")
            raise


# Global service instance (singleton pattern)
_vectorstore_service: Optional[VectorstoreService] = None


def get_vectorstore_service() -> VectorstoreService:
    """Get or create the global vectorstore service instance."""
    global _vectorstore_service
    if _vectorstore_service is None:
        _vectorstore_service = VectorstoreService()
    return _vectorstore_service

