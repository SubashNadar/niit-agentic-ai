"""Unit tests for ``travel_planner.prompts``."""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from travel_planner.prompts import MEMORY_AWARE_PROMPT


def test_prompt_renders_history_and_input() -> None:
    history = [
        HumanMessage(content="I want to visit Japan."),
        AIMessage(content="Great! When are you going?"),
    ]

    messages = MEMORY_AWARE_PROMPT.format_messages(
        chat_history=history,
        input="In October, for 2 weeks.",
    )

    # system, history human, history ai, current user
    assert len(messages) == 4
    assert messages[0].content.startswith("You are a friendly")
    assert messages[1].content == "I want to visit Japan."
    assert messages[2].content == "Great! When are you going?"
    assert messages[3].content == "In October, for 2 weeks."


def test_prompt_handles_empty_history() -> None:
    messages = MEMORY_AWARE_PROMPT.format_messages(
        chat_history=[],
        input="Hello!",
    )

    # system, current user only
    assert len(messages) == 2
    assert messages[1].content == "Hello!"
