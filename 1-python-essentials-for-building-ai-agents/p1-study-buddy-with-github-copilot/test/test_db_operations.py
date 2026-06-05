"""Unit tests for database operations."""

from unittest.mock import MagicMock, patch

import pytest

from db.query_model import LLMQuery


def test_llm_query_model_attributes():
    assert LLMQuery.__tablename__ == "llm_queries_tbl"


@patch("db.db_operations.SessionLocal")
def test_insert_query_record_success(mock_session_local):
    mock_session = MagicMock()
    mock_session_local.return_value = mock_session
    mock_record = MagicMock()
    mock_session.refresh.side_effect = lambda obj: None

    with patch("db.db_operations.LLMQuery", return_value=mock_record):
        from db.db_operations import insert_query_record

        result = insert_query_record("RAG", "Explanation text")

    mock_session.add.assert_called_once()
    mock_session.commit.assert_called_once()
    mock_session.close.assert_called_once()
    assert result is mock_record


@patch("db.db_operations.SessionLocal")
def test_insert_query_record_rollback_on_error(mock_session_local):
    mock_session = MagicMock()
    mock_session_local.return_value = mock_session
    mock_session.commit.side_effect = RuntimeError("db down")

    with patch("db.db_operations.LLMQuery"):
        from db.db_operations import insert_query_record

        with pytest.raises(RuntimeError, match="db down"):
            insert_query_record("RAG", "Explanation text")

    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()
