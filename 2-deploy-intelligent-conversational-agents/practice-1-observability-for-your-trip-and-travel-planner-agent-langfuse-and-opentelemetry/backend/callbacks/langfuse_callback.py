"""
Langfuse Callback Handler Module

Provides a centralized Langfuse callback handler for tracing
LangChain chain executions in the Langfuse dashboard.
"""
from typing import Optional

from dotenv import load_dotenv
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

load_dotenv()


class LangfuseCallbackManager:
    """Singleton manager that reuses one CallbackHandler across requests."""

    def __init__(self) -> None:
        self._handler: Optional[CallbackHandler] = None
        self._client = Langfuse()

    def get_handler(self) -> CallbackHandler:
        if self._handler is None:
            self._handler = CallbackHandler()
        return self._handler

    def flush(self) -> None:
        self._client.flush()


_manager: Optional[LangfuseCallbackManager] = None


def get_langfuse_manager() -> LangfuseCallbackManager:
    global _manager
    if _manager is None:
        _manager = LangfuseCallbackManager()
    return _manager
