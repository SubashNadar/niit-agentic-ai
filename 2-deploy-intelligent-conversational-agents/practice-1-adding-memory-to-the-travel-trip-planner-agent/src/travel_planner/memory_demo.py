"""Task 1 – Memory-Aware Prompt Demo FastAPI app.

This module exposes a small FastAPI application that demonstrates how a
``ChatPromptTemplate`` equipped with ``MessagesPlaceholder`` renders
prior conversation turns. Each call to ``/trip_chat`` appends the new
``HumanMessage`` and the LLM's ``AIMessage`` to a session-scoped list,
simulating persistent conversation context manually.

Run locally::

    uvicorn travel_planner.memory_demo:app --reload
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List

from fastapi import FastAPI, HTTPException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from openai import APIError, APIStatusError, RateLimitError
from pydantic import BaseModel

from travel_planner.config import get_llm
from travel_planner.prompts import MEMORY_AWARE_PROMPT

logger = logging.getLogger(__name__)


class _LazyLLMProxy:
    """Lazy proxy that calls :func:`get_llm` on first use.

    The agent modules used to call ``get_llm()`` at import time, which
    meant the modules could not be imported (e.g. inside pytest
    collection) without a real ``GEMINI_API_KEY`` in the environment.
    This proxy defers construction until the first ``invoke`` call and
    caches the resolved chat model for the rest of the process. Tests
    can therefore mutate the environment and patch ``travel_planner.config.get_llm``
    before the proxy is first touched.
    """

    _resolved = None

    def invoke(self, messages: List[BaseMessage]) -> AIMessage:
        if self._resolved is None:
            self._resolved = get_llm()
        return self._resolved.invoke(messages)


#: Module-level LLM used by :func:`trip_chat`. Backed by a lazy proxy
#: so the module can be imported without ``GEMINI_API_KEY`` being set.
llm = _LazyLLMProxy()

# How many times to retry transient upstream errors before surfacing
# them to the client. The OpenAI client already retries on its own; this
# is a final safety net for cases where retries are exhausted.
INVOKE_RETRIES: int = 3
INVOKE_RETRY_BACKOFF_SECONDS: float = 1.5


def _invoke_with_retry(messages: List[BaseMessage]) -> AIMessage:
    """Invoke the LLM with a small retry loop for transient errors.

    Args:
        messages: The fully-formatted prompt to send to the model.

    Returns:
        The ``AIMessage`` returned by the model.

    Raises:
        HTTPException: If every retry fails with a transient upstream
            error (mapped to HTTP 503) or any other non-transient error
            (mapped to HTTP 500).
    """
    last_exc: Exception | None = None

    for attempt in range(1, INVOKE_RETRIES + 1):
        try:
            return llm.invoke(messages)
        except (RateLimitError, APIStatusError, APIError) as exc:
            last_exc = exc
            status = getattr(exc, "status_code", None) or 503
            logger.warning(
                "LLM invoke failed (attempt %s/%s, status=%s): %s",
                attempt,
                INVOKE_RETRIES,
                status,
                exc,
            )
            if attempt < INVOKE_RETRIES and 500 <= int(status) < 600:
                time.sleep(INVOKE_RETRY_BACKOFF_SECONDS * attempt)
                continue
            break

    # All retries exhausted (or non-retriable).
    status_code = (
        503
        if isinstance(last_exc, (RateLimitError, APIStatusError))
        else 500
    )
    raise HTTPException(
        status_code=status_code,
        detail=(
            "The travel assistant is temporarily unavailable. "
            "Please retry shortly."
        ),
    ) from last_exc

# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------
app: FastAPI = FastAPI(
    title="Memory-Aware Prompt Demo",
    description=(
        "Demonstrates a memory-aware ChatPromptTemplate using "
        "MessagesPlaceholder to surface prior conversation turns."
    ),
)

# ---------------------------------------------------------------------------
# Prompt Template (imported from the shared module)
# ---------------------------------------------------------------------------
prompt = MEMORY_AWARE_PROMPT

# ---------------------------------------------------------------------------
# In-memory chat history store (per session)
# ---------------------------------------------------------------------------
chat_history_store: Dict[str, List[BaseMessage]] = {}


def _get_or_create_history(session_id: str) -> List[BaseMessage]:
    """Return the chat-history list for ``session_id``.

    A new empty list is created on first access. The list is mutated
    in place as the conversation grows.

    Args:
        session_id: Unique identifier for the conversation session.

    Returns:
        The mutable list of ``BaseMessage`` entries for the session.
    """
    if session_id not in chat_history_store:
        chat_history_store[session_id] = []
    return chat_history_store[session_id]


# ---------------------------------------------------------------------------
# Sample Chat History (for direct prompt verification)
# ---------------------------------------------------------------------------
#: A manually constructed list of alternating ``HumanMessage`` /
#: ``AIMessage`` entries used to verify the prompt renders chat history
#: correctly when supplied as ``chat_history``.
SAMPLE_CHAT_HISTORY: List[BaseMessage] = [
    HumanMessage(content="I'm planning a trip to Japan."),
    AIMessage(
        content=(
            "That sounds wonderful! When are you planning to travel "
            "and how long will your trip be?"
        ),
    ),
    HumanMessage(content="I'll go in April for 10 days."),
    AIMessage(
        content=(
            "April is a lovely time to visit Japan for cherry blossoms. "
            "Would you like suggestions for cities to include?"
        ),
    ),
]


# ---------------------------------------------------------------------------
# Request / Response Schemas
# ---------------------------------------------------------------------------
class ChatInput(BaseModel):
    """Schema for the ``/trip_chat`` request body."""

    input: str
    session_id: str


class ChatResponse(BaseModel):
    """Schema for the ``/trip_chat`` response body."""

    session_id: str
    user_input: str
    agent_response: str


# ---------------------------------------------------------------------------
# FastAPI Endpoints
# ---------------------------------------------------------------------------
@app.post("/trip_chat", response_model=ChatResponse)
def trip_chat(payload: ChatInput) -> ChatResponse:
    """Run a single memory-aware chat turn for the given session.

    The endpoint appends the user's input to the session's chat history,
    invokes the LLM with the full history, stores the AI reply, and
    returns both the user input and the agent's response.

    Args:
        payload: A ``ChatInput`` containing the user input and session id.

    Returns:
        A ``ChatResponse`` echoing the session id, user input and the
        agent's reply.
    """
    history: List[BaseMessage] = _get_or_create_history(payload.session_id)

    # Append the new human turn before invoking the LLM.
    history.append(HumanMessage(content=payload.input))

    formatted_prompt = prompt.format_messages(
        chat_history=history,
        input=payload.input,
    )

    ai_message: AIMessage = _invoke_with_retry(formatted_prompt)
    history.append(ai_message)

    return ChatResponse(
        session_id=payload.session_id,
        user_input=payload.input,
        agent_response=ai_message.content,
    )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    """Launch the demo FastAPI app with uvicorn."""
    import uvicorn

    from travel_planner.config import bootstrap

    bootstrap()
    uvicorn.run(
        "travel_planner.memory_demo:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()