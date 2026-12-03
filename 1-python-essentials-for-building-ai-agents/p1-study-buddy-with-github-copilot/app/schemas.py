"""Pydantic request and response models for the AI Tutor API."""

from pydantic import BaseModel, Field


class ConceptRequest(BaseModel):
    """Incoming payload with the Agentic AI concept to explain."""

    concept: str = Field(..., description="Agentic AI concept to explain", example="RAG")


class ExplanationResponse(BaseModel):
    """Successful explanation returned by the LLM."""

    concept: str = Field(..., description="The concept explained")
    explanation: str = Field(..., description="The generated explanation")
    model: str = Field(..., description="AI model used")


class ErrorResponse(BaseModel):
    """Structured error payload for failed requests."""

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    status_code: int = Field(..., description="HTTP status code")
