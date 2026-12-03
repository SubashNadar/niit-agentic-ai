"""Unit tests for ``travel_planner.memory_demo`` without network calls.

The LLM is patched so that the ``/trip_chat`` endpoint can be exercised
end-to-end using FastAPI's ``TestClient``.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, List

import pytest
from fastapi.testclient import TestClient

from travel_planner import memory_demo


class _StubLLM:
    """Minimal stand-in for ``ChatOpenAI`` that records invocations."""

    def __init__(self) -> None:
        self.invocations: List[List[Any]] = []

    def invoke(self, messages: List[Any]) -> Any:
        self.invocations.append(messages)
        last_user = next(
            m.content for m in reversed(messages) if m.type == "human"
        )
        return AIMessageStub(content=f"echo: {last_user}")


class AIMessageStub(SimpleNamespace):
    """Mimics LangChain ``AIMessage`` with a ``content`` attribute."""


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    stub = _StubLLM()
    monkeypatch.setattr(memory_demo, "llm", stub)
    memory_demo.chat_history_store.clear()
    return TestClient(memory_demo.app), stub


def test_trip_chat_appends_messages_and_returns_echo(client: Any) -> None:
    test_client, stub = client

    response = test_client.post(
        "/trip_chat",
        json={"input": "Plan me a trip to Japan", "session_id": "s-1"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "s-1"
    assert body["user_input"] == "Plan me a trip to Japan"
    assert body["agent_response"] == "echo: Plan me a trip to Japan"

    history = memory_demo.chat_history_store["s-1"]
    assert [m.content for m in history] == [
        "Plan me a trip to Japan",
        "echo: Plan me a trip to Japan",
    ]
    assert len(stub.invocations) == 1
    assert stub.invocations[0][-1].content == "Plan me a trip to Japan"
