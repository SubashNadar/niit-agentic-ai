"""Unit tests for app.main routes."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from openai import APIError

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "AI Tutor API"
    assert "/explain" in data["endpoints"]["explain"]


@patch("app.main.insert_query_record")
@patch("app.main.CLOUD_CLIENT")
def test_explain_success(mock_client, mock_insert, client, mock_openai_response):
    mock_client.chat.completions.create.return_value = mock_openai_response

    response = client.post("/explain", json={"concept": "RAG"})

    assert response.status_code == 200
    body = response.json()
    assert body["concept"] == "RAG"
    assert body["explanation"] == "Test explanation about RAG."
    mock_insert.assert_called_once_with(
        user_query="RAG",
        llm_response="Test explanation about RAG.",
    )


@patch("app.main.insert_query_record", side_effect=RuntimeError("db error"))
@patch("app.main.CLOUD_CLIENT")
def test_explain_still_returns_when_db_fails(
    mock_client, mock_insert, client, mock_openai_response
):
    mock_client.chat.completions.create.return_value = mock_openai_response

    response = client.post("/explain", json={"concept": "RAG"})

    assert response.status_code == 200
    mock_insert.assert_called_once()


@patch("app.main.CLOUD_CLIENT")
def test_explain_api_error(mock_client, client):
    mock_client.chat.completions.create.side_effect = APIError(
        "API failed",
        request=MagicMock(),
        body=None,
    )

    response = client.post("/explain", json={"concept": "RAG"})
    assert response.status_code == 500
    assert response.json()["detail"]["error"] == "API Error"


def test_explain_validation_error(client):
    response = client.post("/explain", json={})
    assert response.status_code == 422
