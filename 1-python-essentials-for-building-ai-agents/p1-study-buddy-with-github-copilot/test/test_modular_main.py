"""Unit tests for modular_main routes."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.schemas import ExplanationResponse


@pytest.fixture
def modular_client():
    with patch("modular_main.create_tables"):
        from modular_main import app

        yield TestClient(app)


@patch("modular_main.llm_service.get_explanation")
def test_modular_explain(mock_get_explanation, modular_client):
    mock_get_explanation.return_value = ExplanationResponse(
        concept="RAG",
        explanation="Modular explanation",
        model="gemini-2.0-flash",
    )

    response = modular_client.post("/explain", json={"concept": "RAG"})

    assert response.status_code == 200
    assert response.json()["explanation"] == "Modular explanation"


@patch("modular_main.llm_service.get_explanation")
def test_modular_explain_api_error(mock_get_explanation, modular_client):
    from openai import APIError

    mock_get_explanation.side_effect = APIError(
        "fail",
        request=object(),
        body=None,
    )

    response = modular_client.post("/explain", json={"concept": "RAG"})
    assert response.status_code == 500


def test_modular_root(modular_client):
    response = modular_client.get("/")
    assert response.status_code == 200
    assert response.json()["version"] == "2.0.0"
