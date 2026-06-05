"""Shared pytest fixtures and environment setup."""

import os
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("GEMINI_API_KEY", "test-api-key")
os.environ.setdefault("GEMINI_BASE_URL", "https://example.com/v1beta/openai/")
os.environ.setdefault("GEMINI_MODEL", "gemini-2.0-flash")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/llm_queries_db",
)


@pytest.fixture
def mock_openai_response():
    """Build a mock OpenAI chat completion response."""
    mock_message = MagicMock()
    mock_message.content = "Test explanation about RAG."

    mock_choice = MagicMock()
    mock_choice.message = mock_message

    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


@pytest.fixture
def mock_stream_chunks():
    """Build mock streaming chunks from the OpenAI client."""
    chunk1 = MagicMock()
    chunk1.choices = [MagicMock(delta=MagicMock(content="Hello "))]

    chunk2 = MagicMock()
    chunk2.choices = [MagicMock(delta=MagicMock(content="world"))]

    chunk_done = MagicMock()
    chunk_done.choices = [MagicMock(delta=MagicMock(content=None))]

    return [chunk1, chunk2, chunk_done]


@pytest.fixture
def patch_insert():
    """Prevent real database writes during API tests."""
    with patch("db.db_operations.insert_query_record") as mock_insert:
        mock_insert.return_value = MagicMock(id="00000000-0000-0000-0000-000000000001")
        yield mock_insert
