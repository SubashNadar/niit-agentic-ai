"""
Multi-source document processing service.
Handles file type detection and routes to appropriate loader.
"""

import os
import logging
from pathlib import Path
from typing import List, Optional
from langchain_core.documents import Document

from main.config import logger
from main.services.pdf_loader_service import PDFLoaderService
from main.services.text_loader_service import TextLoaderService
from main.services.html_loader_service import HTMLLoaderService
from main.services.web_loader_service import WebLoaderService

def detect_file_type(file_path: str) -> Optional[str]:
    """
    Detect file type from file extension.
    
    Args:
        file_path: Path to the file
        
    Returns:
        File type string ('pdf', 'txt', 'html', 'docx') or None if unsupported
    """
    file_extension = os.path.splitext(file_path)[1].lower()
    
    if file_extension == ".pdf":
        return "pdf"
    elif file_extension == ".txt":
        return "txt"
    elif file_extension in [".html", ".htm"]:
        return "html"
    elif file_extension == ".docx":
        return "docx"
    else:
        return None

def is_supported_file(file_path: str) -> bool:
    """
    Check if file is supported based on extension.
    
    Args:
        file_path: Path to the file
        
    Returns:
        True if file is supported, False otherwise
    """
    file_type = detect_file_type(file_path)
    return file_type is not None


class DocumentProcessingService:
    """Service for processing documents from multiple sources."""
    
    def __init__(self):
        """Initialize the document processing service."""
        self.logger = logger or logging.getLogger(__name__)
        self.pdf_loader = PDFLoaderService()
        self.text_loader = TextLoaderService()
        self.html_loader = HTMLLoaderService()
        self.web_loader = WebLoaderService()
    
    def process_file(self, file_path: str) -> List[Document]:
        """
        Process a file and return Document objects.
        Automatically detects file type and uses appropriate loader.
        
        Args:
            file_path: Path to the file to process
            
        Returns:
            List of Document objects
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file type is not supported
            Exception: If processing fails
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        file_type = detect_file_type(file_path)

        try:
            if file_type == "pdf":
                return self.pdf_loader.load(file_path)
            elif file_type == "txt":
                return self.text_loader.load(file_path)
            elif file_type == "html":
                return self.html_loader.load(file_path)
            else:
                raise ValueError(f"Unsupported file type for: {file_path}")
        except (FileNotFoundError, ValueError):
            raise
        except Exception as e:
            self.logger.error(f"Failed to process file {file_path}: {e}", exc_info=True)
            raise
    
    def process_url(self, url: str, header_template: Optional[dict] = None) -> List[Document]:
        """
        Process a web URL and return Document objects.
        
        Args:
            url: URL of the web page to process
            header_template: Optional headers for the request
            
        Returns:
            List of Document objects
            
        Raises:
            Exception: If processing fails
        """
        try:
            self.logger.info(f"Processing URL: {url}")
            return self.web_loader.load(url, header_template)
        except Exception as e:
            self.logger.error(f"Failed to process URL {url}: {e}", exc_info=True)
            raise
    
    def process_directory(self, directory: str, recursive: bool = False) -> List[Document]:
        """
        Process all supported files in a directory.
        
        Args:
            directory: Directory path to process
            recursive: Whether to process subdirectories recursively
            
        Returns:
            List of Document objects from all processed files
        """
        if not os.path.exists(directory):
            raise FileNotFoundError(f"Directory not found: {directory}")

        pattern = "**/*" if recursive else "*"
        all_documents: List[Document] = []

        for path in sorted(Path(directory).glob(pattern)):
            if path.is_file() and is_supported_file(str(path)):
                try:
                    all_documents.extend(self.process_file(str(path)))
                except Exception as e:
                    self.logger.error(f"Skipping file {path} due to error: {e}", exc_info=True)

        self.logger.info(f"Processed directory {directory}: {len(all_documents)} document(s) loaded")
        return all_documents

