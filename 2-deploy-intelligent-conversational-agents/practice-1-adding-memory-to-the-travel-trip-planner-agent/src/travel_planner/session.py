"""Per-session ``ChatMessageHistory`` store.

The ``store`` mapping and the ``get_session_history`` callable together
provide the short-term memory backend required by
``RunnableWithMessageHistory`` in ``stateful_agent``.
"""

from __future__ import annotations

from typing import Dict

from langchain_core.chat_history import InMemoryChatMessageHistory

# Public alias so callers can keep importing ``ChatMessageHistory`` even
# though ``langchain.memory.ChatMessageHistory`` was removed in modern
# LangChain releases. ``InMemoryChatMessageHistory`` is its direct
# replacement.
ChatMessageHistory = InMemoryChatMessageHistory

#: In-memory mapping of ``session_id`` → ``ChatMessageHistory``.
#:
#: Each new session id lazily gets a fresh ``ChatMessageHistory`` via
#: :func:`get_session_history`. The store lives for the lifetime of the
#: process; restarting the server clears all sessions by design.
store: Dict[str, ChatMessageHistory] = {}


def get_session_history(session_id: str) -> ChatMessageHistory:
    """Return the ``ChatMessageHistory`` for ``session_id``.

    If no history exists for the given session id, a new empty
    ``ChatMessageHistory`` is created, stored, and returned. This is the
    function passed to ``RunnableWithMessageHistory`` to enable
    per-session memory.

    Args:
        session_id: Unique identifier for the conversation session.

    Returns:
        The ``ChatMessageHistory`` bound to ``session_id``.
    """
    if session_id not in store:
        store[session_id] = ChatMessageHistory()
    return store[session_id]


__all__ = ["ChatMessageHistory", "store", "get_session_history"]
