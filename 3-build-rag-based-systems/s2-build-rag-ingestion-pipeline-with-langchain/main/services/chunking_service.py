"""
Document chunking service.
"""

import logging
from datetime import datetime
from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from main.config import logger, load_config


class ChunkingService:
    """Service for chunking documents into smaller pieces."""
    
    def __init__(self, chunk_size: int = None, chunk_overlap: int = None):
        """
        Initialize the chunking service.
        
        Args:
            chunk_size: Size of each chunk (default from config)
            chunk_overlap: Overlap between chunks (default from config)
        """
        self.logger = logger or logging.getLogger(__name__)
        
        if chunk_size is None or chunk_overlap is None:
            config = load_config()
            chunk_size = chunk_size if chunk_size is not None else config.get('chunk_size', 1000)
            chunk_overlap = chunk_overlap if chunk_overlap is not None else config.get('chunk_overlap', 200)

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )
        
        self.logger.debug(f"ChunkingService initialized: chunk_size={chunk_size}, overlap={chunk_overlap}")
    
    def chunk_documents(self, documents: List[Document]) -> List[Document]:
        """
        Split documents into chunks with overlap.
        
        Args:
            documents: List of Document objects to chunk
            
        Returns:
            List of chunked Document objects
        """
        self.logger.info(f"Chunking {len(documents)} document(s)")

        chunks = self.text_splitter.split_documents(documents)
        upload_time = datetime.utcnow().isoformat()

        for i, chunk in enumerate(chunks):
            source = chunk.metadata.get("source_file") or chunk.metadata.get("source_url") or "unknown"
            page = chunk.metadata.get("page")
            identifier = f"{source}_p{page}_c{i}" if page is not None else f"{source}_c{i}"

            chunk.metadata["chunk_id"] = i
            chunk.metadata["chunk_identifier"] = identifier
            chunk.metadata["chunk_size"] = len(chunk.page_content)
            chunk.metadata["upload_time"] = upload_time

        self.logger.info(f"Created {len(chunks)} chunk(s)")
        return chunks
    
    def chunk_text(self, text: str, metadata: dict = None) -> List[Document]:
        """
        Chunk a single text string into Document objects.
        
        Args:
            text: Text to chunk
            metadata: Optional metadata to attach to chunks
            
        Returns:
            List of chunked Document objects
        """
        doc = Document(page_content=text, metadata=metadata or {})
        return self.chunk_documents([doc])

