"""Travel & Trip Planner Agent with short-term memory.

This package contains:

* ``config``      – environment loading and a cached ``ChatOpenAI`` factory.
* ``prompts``     – reusable ``ChatPromptTemplate`` definitions with
                    ``MessagesPlaceholder`` for chat history.
* ``session``     – per-session ``ChatMessageHistory`` store plus the
                    ``get_session_history`` callable used by
                    ``RunnableWithMessageHistory``.
* ``memory_demo`` – Task 1 FastAPI app demonstrating a memory-aware
                    prompt with manually appended messages.
* ``stateful_agent`` – Task 2 FastAPI app that exposes a fully stateful
                    agent with ``/new-session`` and ``/chat`` endpoints.
"""

__version__ = "0.1.0"