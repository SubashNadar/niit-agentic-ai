"""Unit tests for llm_app_service."""

from unittest.mock import patch

import pytest

from app.schemas import ConceptRequest
from llm_app_service import LLMAppService


@pytest.fixture
def service():
    return LLMAppService()


def test_build_prompt(service):
    prompt = service._build_prompt("RAG")
    assert "RAG" in prompt
    assert "Agentic AI" in prompt


@patch("llm_app_service.insert_query_record")
def test_store_query_logs_on_failure(mock_insert, service):
    mock_insert.side_effect = RuntimeError("db down")
    service.store_query("RAG", "answer")


@patch("llm_app_service.insert_query_record")
def test_get_explanation(mock_insert, service, mock_openai_response):
    with patch.object(
        service.client.chat.completions,
        "create",
        return_value=mock_openai_response,
    ):
        request = ConceptRequest(concept="RAG")
        result = service.get_explanation(request)

    assert result.concept == "RAG"
    assert result.explanation == "Test explanation about RAG."
    mock_insert.assert_called_once_with(
        user_query="RAG",
        llm_response="Test explanation about RAG.",
    )
