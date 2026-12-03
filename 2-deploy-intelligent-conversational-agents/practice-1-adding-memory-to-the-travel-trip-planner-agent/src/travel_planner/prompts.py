"""Shared ``ChatPromptTemplate`` definitions for the trip planner."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# System message used by every memory-aware prompt in this project.
_TRAVEL_SYSTEM_MESSAGE: str = (
    "You are a friendly and knowledgeable travel assistant. "
    "Remember the user's destination, dates, and preferences throughout "
    "the conversation and refer back to them when relevant."
)

#: Memory-aware prompt used by both the demo and the stateful agent.
#:
#: * ``chat_history`` – injected via ``MessagesPlaceholder`` so prior
#:   turns are visible to the LLM.
#: * ``input``        – the current user turn.
MEMORY_AWARE_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    messages=[
        ("system", _TRAVEL_SYSTEM_MESSAGE),
        MessagesPlaceholder(variable_name="chat_history"),
        ("user", "{input}"),
    ],
)


__all__ = ["MEMORY_AWARE_PROMPT"]