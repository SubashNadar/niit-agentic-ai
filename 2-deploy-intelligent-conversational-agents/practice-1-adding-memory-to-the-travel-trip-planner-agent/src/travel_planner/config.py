"""Centralised configuration: environment loading and LLM factory."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, List

from langchain_core.messages import AIMessage, BaseMessage
from langchain_openai import ChatOpenAI

# ``load_dotenv`` runs once at import time so the rest of the project
# (and uvicorn workers) can rely on ``os.environ`` already being
# populated. The search starts from the project root (the directory
# containing ``src/``) and falls back to the current working directory,
# so the file is found regardless of where the server is launched from.

_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent


def _resolve_env_paths() -> List[Path]:
    """Return candidate ``.env`` paths, current working directory first.

    The current working directory is searched first so launching the
    server from a different directory (e.g. inside a Docker container
    or a test fixture) picks up the ``.env`` nearest to the process.
    The project root is included as a fallback.
    """
    cwd_env = Path.cwd() / ".env"
    paths: List[Path] = [cwd_env] if cwd_env.is_file() else []
    root_env = _PROJECT_ROOT / ".env"
    if root_env.is_file() and root_env not in paths:
        paths.append(root_env)
    return paths


def _load_dotenv_once() -> Path | None:
    """Load the first existing ``.env`` file and return its path.

    Returns:
        The path of the ``.env`` file that was loaded, or ``None`` if
        no file was found (in which case the existing process
        environment is used as-is).
    """
    from dotenv import load_dotenv

    for candidate in _resolve_env_paths():
        # ``override=False`` preserves any value the user already
        # exported in their shell, only filling in the missing ones.
        load_dotenv(candidate, override=False)
        return candidate
    return None


#: Absolute path of the ``.env`` file that was loaded, if any.
LOADED_ENV_FILE: Path | None = _load_dotenv_once()

DEFAULT_MODEL_NAME: str = "gemini-2.0-flash"
DEFAULT_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
#: Maximum number of automatic retries for transient upstream errors
#: (e.g. Gemini returning 503 "high demand"). The OpenAI client raises
#: ``InternalServerError`` on each failed attempt before succeeding.
DEFAULT_MAX_RETRIES: int = 5


def bootstrap() -> None:
    """Re-load ``.env`` and clear any cached LLM instance.

    Call this from app entry points (``main()`` functions, console
    scripts) before the FastAPI app starts serving traffic. Useful in
    long-running processes where the ``.env`` file may have been
    edited since the process started.
    """
    from dotenv import load_dotenv

    for candidate in _resolve_env_paths():
        load_dotenv(candidate, override=False)
        break
    get_llm.cache_clear()


class OfflineEchoLLM:
    """Deterministic stand-in for ``ChatOpenAI`` used in offline mode.

    When ``TRAVEL_PLANNER_OFFLINE=1`` is set, :func:`get_llm` returns an
    instance of this class instead of calling Gemini. The class mirrors
    the small surface of ``ChatOpenAI`` that the rest of the project
    uses (``invoke(messages)`` → ``AIMessage``), so memory, prompts, and
    HTTP endpoints can be exercised end-to-end without network access.

    The reply simply echoes the last user message, prefixed with a short
    banner, so it is obvious that the offline mode is engaged.
    """

    OFFLINE_BANNER: str = "[offline echo]"

    def invoke(self, messages: Any, **kwargs: Any) -> AIMessage:
        """Return an ``AIMessage`` echoing the most recent human turn.

        Accepts either a list of ``BaseMessage`` instances or a
        ``ChatPromptValue`` (the type returned by LangChain prompt
        templates when used inside a chain). If the prompt contains
        no ``HumanMessage`` (e.g. an empty history), an empty
        ``AIMessage`` is returned so callers can detect "nothing to
        echo".

        Args:
            messages: The prompt or list of messages rendered by the
                agent.
            **kwargs: Ignored; present for interface compatibility with
                ``BaseChatModel.invoke``.

        Returns:
            A synthetic ``AIMessage`` whose content is deterministic.
        """
        if hasattr(messages, "to_messages"):
            messages = messages.to_messages()
        if not isinstance(messages, list):
            messages = list(messages)

        last_user = next(
            (m.content for m in reversed(messages) if getattr(m, "type", None) == "human"),
            None,
        )
        if not last_user:
            return AIMessage(content="")
        return AIMessage(content=f"{self.OFFLINE_BANNER} {last_user}")

    # LangChain's ``BaseChatModel`` expects ``__call__``; provide a
    # trivial compatibility shim so this works wherever a chat model
    # is used directly.
    def __call__(self, messages: Any, **kwargs: Any) -> AIMessage:  # pragma: no cover
        if isinstance(messages, list):
            return self.invoke(messages)
        return AIMessage(content=str(messages))


def _build_online_llm() -> ChatOpenAI:
    """Construct the production ``ChatOpenAI`` client with retry tuning.

    Raises:
        ValueError: If ``GEMINI_API_KEY`` is not present in either the
            process environment or the loaded ``.env`` file. The error
            message reports the path of the ``.env`` file that was
            searched (if any) so a misconfiguration is obvious.
    """
    api_key: str | None = os.getenv("GEMINI_API_KEY")
    if not api_key:
        env_hint = (
            f" (looked in: {LOADED_ENV_FILE or 'no .env file found'})"
            if LOADED_ENV_FILE is not None
            else " (no .env file was found in the project root)"
        )
        raise ValueError(
            "GEMINI_API_KEY not found in environment or .env file" + env_hint
            + ". Either set GEMINI_API_KEY in your shell, add it to the "
            "project's .env file, or run with TRAVEL_PLANNER_OFFLINE=1 "
            "to use the offline echo LLM."
        )

    max_retries: int = int(os.getenv("GEMINI_MAX_RETRIES", str(DEFAULT_MAX_RETRIES)))
    timeout: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))

    return ChatOpenAI(
        model=os.getenv("GEMINI_MODEL_NAME", DEFAULT_MODEL_NAME),
        api_key=api_key,
        base_url=os.getenv("GEMINI_BASE_URL", DEFAULT_BASE_URL),
        max_retries=max_retries,
        timeout=timeout,
    )


@lru_cache(maxsize=1)
def get_llm():
    """Return a process-wide LLM instance.

    The LLM is cached so every FastAPI request reuses the same client.
    By default a real ``ChatOpenAI`` pointed at Gemini is returned; if
    ``TRAVEL_PLANNER_OFFLINE=1`` is set in the environment, an
    :class:`OfflineEchoLLM` is returned instead so the API can be
    exercised without any network access.

    Returns:
        A chat-model-like object exposing ``invoke(messages)``.
    """
    if os.getenv("TRAVEL_PLANNER_OFFLINE", "").lower() in {"1", "true", "yes"}:
        return OfflineEchoLLM()

    return _build_online_llm()


def is_offline_mode() -> bool:
    """Return ``True`` if :func:`get_llm` will return the offline echo LLM."""
    return os.getenv("TRAVEL_PLANNER_OFFLINE", "").lower() in {"1", "true", "yes"}