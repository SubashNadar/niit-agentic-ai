import importlib
import types
import sys

import pytest

from fastapi.testclient import TestClient


def test_explain_uses_cloud_client(monkeypatch):
    # Ensure the cloud model branch (client.models.generate_content) is used
    import app.services.cloud_model as cloud

    cloud.MODEL = "test-model"

    class Resp:
        text = "genai says: recursion is ..."

    def fake_generate(model, contents):
        return Resp()

    monkeypatch.setattr(cloud.client.models, "generate_content", fake_generate)

    from app.main import app

    # Reset in-memory limiter to avoid cross-test interference
    if hasattr(app.state.limiter, "_storage"):
        app.state.limiter._storage.clear()

    client = TestClient(app)

    r = client.post("/explain", json={"topic": "Recursion", "level": "beginner"})
    assert r.status_code == 200
    data = r.json()
    assert "genai says" in data["explanation"]


def test_explain_cloud_raises_500(monkeypatch):
    import app.services.cloud_model as cloud

    cloud.MODEL = "test-model"

    def fake_generate(model, contents):
        raise RuntimeError("cloud fail")

    monkeypatch.setattr(cloud.client.models, "generate_content", fake_generate)

    from app.main import app

    if hasattr(app.state.limiter, "_storage"):
        app.state.limiter._storage.clear()

    client = TestClient(app)

    r = client.post("/explain", json={"topic": "X", "level": "beginner"})
    assert r.status_code == 500


def test_personalize_uses_local_ollama(monkeypatch):
    import app.services.local_model as local

    local.MODEL = "local-test"

    def fake_chat(model, messages):
        return {"message": {"content": "ollama response"}}

    monkeypatch.setattr(local, "ollama", types.SimpleNamespace(chat=fake_chat))

    from app.main import app

    if hasattr(app.state.limiter, "_storage"):
        app.state.limiter._storage.clear()

    client = TestClient(app)

    r = client.post("/personalize", json={"topic": "Recursion", "level": "beginner"})
    assert r.status_code == 200
    data = r.json()
    assert "ollama response" in data["explanation"]


def test_personalize_raises_500(monkeypatch):
    import app.services.local_model as local

    local.MODEL = "local-test"

    def fake_chat(model, messages):
        raise RuntimeError("local fail")

    monkeypatch.setattr(local, "ollama", types.SimpleNamespace(chat=fake_chat))

    from app.main import app

    client = TestClient(app)

    r = client.post("/personalize", json={"topic": "Recursion", "level": "beginner"})
    assert r.status_code == 500


def test_stream_success_and_failure(monkeypatch):
    import app.services.local_model as local

    # success
    local.MODEL = "local-test"

    def fake_chat_ok(model, messages):
        return {"message": {"content": "word1 word2"}}

    monkeypatch.setattr(local, "ollama", types.SimpleNamespace(chat=fake_chat_ok))

    from app.main import app

    if hasattr(app.state.limiter, "_storage"):
        app.state.limiter._storage.clear()

    client = TestClient(app)

    r = client.post("/explain/stream", json={"topic": "Recursion", "level": "beginner"})
    assert r.status_code == 200
    # streaming SSE uses 'data: ' prefixes
    assert "data:" in r.text

    # failure: make get_local_explanation raise — patch the function used by
    # the running app (app.main imported the function during module import).
    import app.main as am

    def fake_get(topic):
        raise RuntimeError("boom in local")

    monkeypatch.setattr(am, "get_local_explanation", fake_get)

    r2 = client.post("/explain/stream", json={"topic": "Recursion", "level": "beginner"})
    # If the generator raises, the app converts to HTTPException(500)
    assert r2.status_code == 500


# The reload-based slowapi test was removed because reloading app modules can
# interfere with FastAPI's registered exception handlers (class identity).
# Below we add focused unit tests in a dedicated file that exercise the
# fallback Limiter and SlowAPIMiddleware without reloading modules.
