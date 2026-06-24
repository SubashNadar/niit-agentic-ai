"""Task 2 – Stateful Travel & Trip Planner FastAPI app.

This module exposes a FastAPI application whose underlying agent is
stateful across turns within a session, using
``RunnableWithMessageHistory`` plus an in-memory session store.

Endpoints
---------
* ``POST /new-session`` – returns a freshly generated UUID4 session id.
* ``POST /chat``        – accepts ``input`` + ``session_id`` and replies
                          using the session's accumulated history.

Run locally::

    uvicorn travel_planner.stateful_agent:app --reload
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from langchain_core.runnables import Runnable
from langchain_core.runnables.history import RunnableWithMessageHistory
from openai import APIError, APIStatusError, RateLimitError
from pydantic import BaseModel

from travel_planner.config import get_llm
from travel_planner.prompts import MEMORY_AWARE_PROMPT
from travel_planner.session import get_session_history

logger = logging.getLogger(__name__)

# Final safety net retries applied around ``RunnableWithMessageHistory``.
# The underlying ``ChatOpenAI`` already retries on its own (``max_retries``);
# this loop is here in case the chain raises a non-retryable variant of
# the OpenAI client errors (e.g. when ``RunnableWithMessageHistory``
# re-raises after persisting the message).
INVOKE_RETRIES: int = 3
INVOKE_RETRY_BACKOFF_SECONDS: float = 1.5


class _LazyLLMRunnable(Runnable):
    """``Runnable`` that resolves the LLM on first invocation.

    Inheriting from :class:`langchain_core.runnables.Runnable` lets the
    proxy compose with other Runnables via ``|`` (e.g.
    ``MEMORY_AWARE_PROMPT | llm``) while still deferring the actual
    chat-model construction until the first call. The construction
    step is what reads ``GEMINI_API_KEY`` from the environment, so the
    module can be imported without any keys configured – perfect for
    unit tests that exercise the prompt + chain in isolation.
    """

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        if not hasattr(self, "_resolved") or self._resolved is None:
            self._resolved = get_llm()
        # Some chat models accept ``config``; others (and the offline
        # echo) do not. We pass ``config`` through only when the
        # resolved model is a real ``BaseChatModel`` instance.
        if config is not None and hasattr(self._resolved, "get_num_tokens"):
            return self._resolved.invoke(input, config=config, **kwargs)
        return self._resolved.invoke(input, **kwargs)


#: Module-level LLM used by the core chain (resolved lazily on first call).
llm = _LazyLLMRunnable()

# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------
app: FastAPI = FastAPI(
    title="Stateful Travel & Trip Planner Agent",
    description=(
        "A multi-turn travel assistant that retains conversation context "
        "across requests within the same session using LangChain memory."
    ),
)

# ---------------------------------------------------------------------------
# LLM + Core LCEL Chain
# ---------------------------------------------------------------------------
# ``llm`` is a lazy ``Runnable``; the chain is built once at import
# time, and the underlying chat model is resolved on the first call.
core_chain: Runnable = MEMORY_AWARE_PROMPT | llm

# ---------------------------------------------------------------------------
# Wrap with Session-Based Memory
# ---------------------------------------------------------------------------
# ``RunnableWithMessageHistory`` automatically loads the session's prior
# messages into the ``chat_history`` placeholder before each call and
# appends the latest exchange (human input + AI reply) afterwards.
# ``input_messages_key`` and ``history_messages_key`` bind the chain's
# I/O to the prompt template's variable names.
stateful_chain: RunnableWithMessageHistory = RunnableWithMessageHistory(
    runnable=core_chain,
    get_session_history=get_session_history,
    input_messages_key="input",
    history_messages_key="chat_history",
)


# ---------------------------------------------------------------------------
# Request / Response Schemas
# ---------------------------------------------------------------------------
class ChatInput(BaseModel):
    """Schema for the ``/chat`` request body."""

    input: str
    session_id: str


class NewSessionResponse(BaseModel):
    """Schema for the ``/new-session`` response body."""

    session_id: str


class ChatResponse(BaseModel):
    """Schema for the ``/chat`` response body."""

    session_id: str
    user_input: str
    agent_response: str


# ---------------------------------------------------------------------------
# FastAPI Endpoints
# ---------------------------------------------------------------------------
@app.post("/new-session", response_model=NewSessionResponse)
def new_session() -> NewSessionResponse:
    """Create a new conversation session.

    Returns:
        A ``NewSessionResponse`` containing a freshly generated UUID4
        identifier the client can use to scope subsequent ``/chat``
        calls.
    """
    return NewSessionResponse(session_id=str(uuid.uuid4()))


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatInput) -> ChatResponse:
    """Run a single chat turn against the stateful agent.

    Args:
        payload: A ``ChatInput`` containing the user input and the
            session id that scopes the conversation history.

    Returns:
        A ``ChatResponse`` echoing the session id, user input and the
        agent's reply.
    """
    runnable_config: Dict[str, Dict[str, str]] = {
        "configurable": {"session_id": payload.session_id},
    }

    last_exc: Exception | None = None
    result: Any = None
    for attempt in range(1, INVOKE_RETRIES + 1):
        try:
            result = stateful_chain.invoke(
                {"input": payload.input},
                config=runnable_config,
            )
            last_exc = None
            break
        except (RateLimitError, APIStatusError, APIError) as exc:
            last_exc = exc
            status = getattr(exc, "status_code", None) or 503
            logger.warning(
                "Stateful chain failed (attempt %s/%s, status=%s): %s",
                attempt,
                INVOKE_RETRIES,
                status,
                exc,
            )
            if attempt < INVOKE_RETRIES and 500 <= int(status) < 600:
                time.sleep(INVOKE_RETRY_BACKOFF_SECONDS * attempt)
                continue
            break

    if last_exc is not None or result is None:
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

    agent_response: str = (
        result.content if hasattr(result, "content") else str(result)
    )

    return ChatResponse(
        session_id=payload.session_id,
        user_input=payload.input,
        agent_response=agent_response,
    )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    """Launch the stateful FastAPI app with uvicorn."""
    import uvicorn

    from travel_planner.config import bootstrap

    bootstrap()
    uvicorn.run(
        "travel_planner.stateful_agent:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()