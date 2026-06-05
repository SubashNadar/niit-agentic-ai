"""Unit tests for Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.schemas import ConceptRequest, ErrorResponse, ExplanationResponse


def test_concept_request_valid():
    request = ConceptRequest(concept="RAG")
    assert request.concept == "RAG"


def test_concept_request_missing_concept():
    with pytest.raises(ValidationError):
        ConceptRequest()


def test_explanation_response_valid():
    response = ExplanationResponse(
        concept="RAG",
        explanation="Retrieval-Augmented Generation combines search with LLMs.",
        model="gemini-2.0-flash",
    )
    assert response.concept == "RAG"
    assert "Retrieval" in response.explanation


def test_error_response_valid():
    error = ErrorResponse(error="API Error", message="timeout", status_code=500)
    assert error.status_code == 500
