import pytest

from fastapi.testclient import TestClient

from app.main import app


def make_client():
    # create a fresh TestClient and reset limiter storage to avoid test
    # interference from the in-memory limiter used when slowapi isn't
    # installed.
    if hasattr(app.state.limiter, "_storage"):
        app.state.limiter._storage.clear()
    return TestClient(app)


# ---------------- ROOT ---------------- #

@pytest.mark.integration
def test_home():

    client = make_client()

    response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "message": "Study Buddy API Running"
    }


# ---------------- EXPLAIN ---------------- #

@pytest.mark.integration
def test_explain_endpoint():

    client = make_client()

    response = client.post(
        "/explain",
        json={
            "topic": "Binary Search",
            "level": "beginner"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert "explanation" in data

    assert data["topic"] == "Binary Search"


# ---------------- PERSONALIZE ---------------- #

@pytest.mark.integration
def test_personalize_endpoint():
    import app.services.local_model as local

    # Force placeholder path for deterministic behavior in CI/local runs
    local.MODEL = ""

    client = make_client()

    response = client.post(
        "/personalize",
        json={
            "topic": "Recursion",
            "level": "beginner"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert "explanation" in data


# ---------------- VALIDATION ---------------- #

@pytest.mark.integration
def test_validation_error():

    client = make_client()

    response = client.post(
        "/explain",
        json={}
    )

    assert response.status_code == 422


# ---------------- RATE LIMIT ---------------- #

@pytest.mark.integration
def test_rate_limit():

    client = make_client()

    for _ in range(3):
        client.post(
            "/explain",
            json={
                "topic": "Python",
                "level": "beginner"
            }
        )

    response = client.post(
        "/explain",
        json={
            "topic": "Python",
            "level": "beginner"
        }
    )

    assert response.status_code == 429