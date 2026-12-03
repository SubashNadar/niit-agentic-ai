"""
Web Document Loader Service

This service handles loading documents from web pages using WebBaseLoader.
Provides a clean, reusable interface for web document loading operations.
"""

from typing import List, Optional, Union
import logging
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.documents import Document
import bs4

logger = logging.getLogger(__name__)


class WebLoaderService:
    """Service for loading documents from web pages."""
    
    def __init__(self):
        """Initialize the web loader service."""
        self.logger = logger

    def _load_single_web_page(self, url: str) -> List[Document]:
        """
        Internal method to load a single web page safely.

        Args:
            url: URL of the web page to load

        Returns:
            List of Document objects (empty list if loading fails)
        """
        try:
            self.logger.info(f"Loading web page: {url}")
            strainer = bs4.SoupStrainer(["p", "h1", "h2", "h3", "h4", "li", "article", "main", "div"])
            loader = WebBaseLoader(web_paths=[url], bs_kwargs={"parse_only": strainer})
            documents = loader.load()

            for doc in documents:
                doc.metadata["source_url"] = url
                doc.metadata["file_type"] = "web"

            self.logger.info(f"Loaded {len(documents)} document(s) from {url}")
            return documents
        except Exception as e:
            self.logger.error(f"Failed to load web page {url}: {e}", exc_info=True)
            return []
    
    def load_web_pages(
        self,
        source: Optional[Union[str, List[str]]] = None
    ) -> List[Document]:
        """
        Load web page(s) safely. Handles single URL or multiple URLs.
        
        Args:
            source: Single URL string, or list of URL strings.
            
        Returns:
            List of Document objects (empty list if loading fails)
            
        Examples:
            # Load single URL
            docs = service.load_web_pages("https://example.com")
            
            # Load multiple URLs
            docs = service.load_web_pages(["https://example.com", "https://another.com"])
        """
        if source is None:
            self.logger.warning("No URL(s) provided to load_web_pages")
            return []

        urls = [source] if isinstance(source, str) else list(source)

        documents: List[Document] = []
        for url in urls:
            documents.extend(self._load_single_web_page(url))

        return documents

    def load(self, url: str, header_template: Optional[dict] = None) -> List[Document]:
        """
        Backward-compatible wrapper for existing callers. 'header_template' is ignored.
        """
        return self._load_single_web_page(url)

