"""
API routes and models for vectorstore operations.
"""

import logging
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from main.services.vectorstore_service import get_vectorstore_service

logger = logging.getLogger(__name__)

# --------------------------
# Pydantic Models
# --------------------------

class UploadDataRequest(BaseModel):
    """Request model for uploading string data."""
    doc_id: str = Field(..., description="Unique identifier for the document")
    content: str = Field(..., description="The text content to add to the vectorstore")
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional metadata to attach to the document (e.g., document name, category, etc.)"
    )


class UploadDataResponse(BaseModel):
    """Response model for upload operation."""
    success: bool = Field(..., description="Whether the upload was successful")
    message: str = Field(..., description="Status message")
    document_id: Optional[str] = Field(default=None, description="ID of the inserted document")


class QueryRequest(BaseModel):
    """Request model for querying the vectorstore."""
    query: str = Field(..., description="The search query text")
    top_k: Optional[int] = Field(
        default=1,
        ge=1,
        le=10,
        description="Number of results to return (1-10, default: 1)"
    )


class QueryResult(BaseModel):
    """Model for a single query result."""
    content: str = Field(..., description="The document content")
    metadata: Dict[str, Any] = Field(..., description="Document metadata")


class QueryResponse(BaseModel):
    """Response model for query operation."""
    success: bool = Field(..., description="Whether the query was successful")
    query: str = Field(..., description="The original query")
    results: List[QueryResult] = Field(..., description="List of query results")
    count: int = Field(..., description="Number of results returned")


# --------------------------
# API Routes
# --------------------------

router = APIRouter(prefix="/api/v1", tags=["vectorstore"])


@router.post("/upload", response_model=UploadDataResponse, status_code=status.HTTP_201_CREATED)
async def upload_data(request: UploadDataRequest):
    """
    Upload/add string data to the vectorstore.
    
    - **doc_id**: Unique identifier for the document (required)
    - **content**: The text content to add
    - **metadata**: Optional metadata (e.g., document name, category, etc.)
    """
    try:
        service = get_vectorstore_service()

        metadata = dict(request.metadata or {})
        metadata["doc_id"] = request.doc_id

        document_id = service.add_document(request.content, metadata)

        return UploadDataResponse(
            success=True,
            message="Document added successfully",
            document_id=document_id
        )
    except ValueError as e:
        logger.error(f"Validation error during upload: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ConnectionError as e:
        logger.error(f"Database connection error during upload: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vectorstore is currently unavailable",
        )
    except Exception as e:
        logger.error(f"Failed to upload document: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document",
        )


@router.post("/query", response_model=QueryResponse)
async def query_vectorstore(request: QueryRequest):
    """
    Query the vectorstore for similar documents.
    
    - **query**: The search query text
    - **top_k**: Number of results to return (1-10, default: 1)
    """
    try:
        service = get_vectorstore_service()

        results = service.query(request.query, top_k=request.top_k)

        query_results = [
            QueryResult(content=r["content"], metadata=r["metadata"])
            for r in results
        ]

        return QueryResponse(
            success=True,
            query=request.query,
            results=query_results,
            count=len(query_results)
        )
    except ValueError as e:
        logger.error(f"Validation error during query: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ConnectionError as e:
        logger.error(f"Database connection error during query: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vectorstore is currently unavailable",
        )
    except Exception as e:
        logger.error(f"Failed to query vectorstore: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query vectorstore",
        )
