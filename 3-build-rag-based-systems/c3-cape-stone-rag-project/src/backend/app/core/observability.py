"""Langfuse observability: tracing, prompt management, cost, and faithfulness-score
reporting for the live generation path (STRATEGY.md §8, constitution.md Principle VIII).

Optional/offline-safe like every other integration in this codebase: unset
LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY (`settings.has_langfuse` False) means every
function below is a no-op and generation behaves exactly as if `langfuse` weren't
installed. Any unexpected exception talking to Langfuse is swallowed the same way — an
unreachable Langfuse host must never fail, slow, or block a real request.

This is a side-channel only: it must never become a second source of truth for
faithfulness (that stays `app/services/guardrails/citation_grounding.py`, see
`score_faithfulness`) and must never replace the offline-safe custom eval harness
(`app/eval/`, see its module docstring).
"""

import contextvars
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from app.config import Settings

# Tracks the active request's Langfuse trace id across the generation span's lifetime so
# a score can still be attached after that span has closed (citation-grounding guardrails
# run after `generate_tokens()` has already been fully consumed — see
# `services/guardrails/pipeline.py`). Contextvars are per-request here: FastAPI propagates
# a copy of the current context into both the async event-stream path and the
# threadpool-executed sync `query()` path, so concurrent requests never share a value.
_current_trace_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "langfuse_trace_id", default=None
)


@lru_cache
def _client_for(public_key: str, secret_key: str, host: str) -> Any:
    from langfuse import Langfuse

    return Langfuse(public_key=public_key, secret_key=secret_key, host=host)


def get_langfuse_client(settings: Settings) -> Any | None:
    """Cached Langfuse client, or None when unconfigured."""
    if not settings.has_langfuse:
        return None
    return _client_for(
        settings.langfuse_public_key, settings.langfuse_secret_key, settings.langfuse_host
    )


def get_prompt(settings: Settings, name: str, fallback: str) -> str:
    """Fetch a text prompt from Langfuse Prompt Management (label "production"), always
    falling back to the given local hardcoded string on any failure — unconfigured
    Langfuse, an unreachable host, or a missing prompt name (constitution.md Principle
    VIII: a prompt fetch must never break generation).
    """
    client = get_langfuse_client(settings)
    if client is None:
        return fallback
    try:
        prompt = client.get_prompt(name, label="production", type="text", fallback=fallback)
        return prompt.prompt
    except Exception:  # noqa: BLE001 - fall back rather than break generation
        return fallback


@contextmanager
def generation_span(
    settings: Settings, *, name: str, model: str, input_payload: Any
) -> Iterator[Any | None]:
    """Context manager yielding a Langfuse generation observation (or None when
    unconfigured). Update it in-place via `.update(output=..., usage_details=...)` as the
    stream progresses. Records the trace id in `_current_trace_id` so
    `score_faithfulness` can attach a score after this span has closed.
    """
    client = get_langfuse_client(settings)
    if client is None:
        yield None
        return
    try:
        with client.start_as_current_observation(
            name=name, as_type="generation", model=model, input=input_payload
        ) as generation:
            _current_trace_id.set(client.get_current_trace_id())
            yield generation
    except Exception:  # noqa: BLE001 - tracing must never break generation
        yield None


def score_faithfulness(settings: Settings, value: float, *, comment: str | None = None) -> None:
    """Report a faithfulness score derived from the citation-grounding guardrail's own
    result (constitution.md Principle VIII — never a second, Langfuse-judge-derived
    definition of faithfulness). No-op when unconfigured or when no generation span ran
    in this request (e.g. the SQL/CLARIFY routes, which never reach this guardrail).
    """
    client = get_langfuse_client(settings)
    if client is None:
        return
    trace_id = _current_trace_id.get()
    if trace_id is None:
        return
    try:
        client.create_score(
            trace_id=trace_id,
            name="faithfulness",
            value=value,
            data_type="NUMERIC",
            comment=comment,
        )
    except Exception:  # noqa: BLE001 - scoring must never break generation
        pass
