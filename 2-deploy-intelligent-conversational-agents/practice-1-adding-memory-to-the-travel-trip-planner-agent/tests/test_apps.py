"""Unit tests for ``travel_planner.memory_demo`` and ``stateful_agent``.

Both apps are exercised end-to-end with FastAPI's ``TestClient`` using a
stub LLM that simulates both successful replies and transient upstream
errors.
"""

from __future__ import annotations

from importlib import reload
from typing import Any, List

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from openai import APIStatusError

import travel_planner.config as config
import travel_planner.memory_demo as memory_demo
import travel_planner.session as session_module
import travel_planner.stateful_agent as stateful_agent


def _make_503_error() -> APIStatusError:
    """Build a real ``APIStatusError`` for the installed openai version."""
    request = httpx.Request("POST", "https://example.com")
    response = httpx.Response(
        status_code=503,
        request=request,
        json={
            "error": {
                "code": 503,
                "message": "Simulated 503 high demand",
                "status": "UNAVAILABLE",
            }
        },
    )
    return APIStatusError(
        "Simulated 503 high demand",
        response=response,
        body=response.json(),
    )


class _FlakyLLM:
    """LLM stub that fails ``fail_times`` times before succeeding."""

    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0

    def invoke(self, messages: List[Any]) -> AIMessage:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise _make_503_error()
        last_user = next(
            (m.content for m in reversed(messages) if m.type == "human"),
            "",
        )
        return AIMessage(content=f"echo: {last_user}")


class _FailingLLM:
    """LLM stub that always raises 503."""

    def __init__(self) -> None:
        self.calls = 0

    def invoke(self, messages: List[Any]) -> AIMessage:
        self.calls += 1
        raise _make_503_error()


@pytest.fixture()
def _offline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRAVEL_PLANNER_OFFLINE", "1")
    reload(config)
    config.get_llm.cache_clear()


def test_trip_chat_succeeds_after_transient_failures(
    _offline_mode: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = _FlakyLLM(fail_times=2)
    monkeypatch.setattr(memory_demo, "llm", stub)
    memory_demo.chat_history_store.clear()
    client = TestClient(memory_demo.app)

    response = client.post(
        "/trip_chat",
        json={"input": "Hello", "session_id": "s-1"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["agent_response"] == "echo: Hello"
    # Initial call + 2 retries + final success.
    assert stub.calls == 3


def test_trip_chat_returns_503_after_exhausted_retries(
    _offline_mode: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = _FailingLLM()
    monkeypatch.setattr(memory_demo, "llm", stub)
    monkeypatch.setattr(memory_demo, "INVOKE_RETRIES", 2)
    monkeypatch.setattr(memory_demo, "INVOKE_RETRY_BACKOFF_SECONDS", 0.0)
    memory_demo.chat_history_store.clear()
    client = TestClient(memory_demo.app)

    response = client.post(
        "/trip_chat",
        json={"input": "Hello", "session_id": "s-1"},
    )

    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"].lower()
    assert stub.calls == 2


def test_stateful_chat_persists_memory_offline(
    _offline_mode: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Reset the proxy so the test's env (offline mode) is honoured and
    # force the underlying LLM to be ``OfflineEchoLLM``.
    stateful_agent.llm._resolved = None
    monkeypatch.setattr(config, "get_llm", lambda: config.OfflineEchoLLM())
    session_module.store.clear()
    client = TestClient(stateful_agent.app)

    new = client.post("/new-session")
    assert new.status_code == 200
    session_id = new.json()["session_id"]

    first = client.post(
        "/chat",
        json={"input": "I want to visit Italy", "session_id": session_id},
    )
    assert first.status_code == 200, first.text
    assert first.json()["agent_response"] == "[offline echo] I want to visit Italy"

    second = client.post(
        "/chat",
        json={"input": "for 5 days", "session_id": session_id},
    )
    assert second.status_code == 200, second.text
    assert second.json()["agent_response"] == "[offline echo] for 5 days"

    history = session_module.store[session_id]
    contents = [m.content for m in history.messages]
    assert contents == [
        "I want to visit Italy",
        "[offline echo] I want to visit Italy",
        "for 5 days",
        "[offline echo] for 5 days",
    ]


def test_stateful_chat_returns_503_on_persistent_upstream_error(
    _offline_mode: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Stub the underlying core chain to always raise a transient error.
    class _RaisingChain:
        def invoke(self, *_args: Any, **_kwargs: Any) -> Any:
            raise _make_503_error()

    stateful_chain = type("S", (), {"invoke": lambda self, *a, **k: _RaisingChain().invoke(*a, **k)})()
    monkeypatch.setattr(stateful_agent, "stateful_chain", stateful_chain)
    monkeypatch.setattr(stateful_agent, "INVOKE_RETRIES", 2)
    monkeypatch.setattr(stateful_agent, "INVOKE_RETRY_BACKOFF_SECONDS", 0.0)
    session_module.store.clear()
    client = TestClient(stateful_agent.app)

    response = client.post(
        "/chat",
        json={"input": "Hello", "session_id": "s-1"},
    )

    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"].lower()
