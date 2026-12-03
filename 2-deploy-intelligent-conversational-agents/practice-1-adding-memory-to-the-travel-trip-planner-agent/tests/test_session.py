"""Unit tests for ``travel_planner.session``."""

from __future__ import annotations

import pytest

from travel_planner import session


@pytest.fixture(autouse=True)
def _reset_store() -> None:
    """Reset the module-level store between tests."""
    session.store.clear()
    yield
    session.store.clear()


def test_get_session_history_creates_new_history() -> None:
    history = session.get_session_history("session-a")

    assert "session-a" in session.store
    assert history is session.store["session-a"]
    assert history.messages == []


def test_get_session_history_returns_same_instance() -> None:
    first = session.get_session_history("session-a")
    first.add_user_message("hello")

    second = session.get_session_history("session-a")

    assert first is second
    assert [m.content for m in second.messages] == ["hello"]


def test_different_sessions_are_independent() -> None:
    a = session.get_session_history("session-a")
    b = session.get_session_history("session-b")

    a.add_user_message("for a")
    b.add_user_message("for b")

    assert [m.content for m in a.messages] == ["for a"]
    assert [m.content for m in b.messages] == ["for b"]
