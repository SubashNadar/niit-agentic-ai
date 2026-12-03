"""Thin LLM client wrapper for answer generation.

Offline-safe: when Azure OpenAI isn't configured (`settings.has_azure_openai` is False),
`generate_tokens()` yields a deterministic stub token stream built from the retrieved
chunk text instead of raising or hanging, so the SSE `/query/stream` endpoint (and the
non-streaming `/query` endpoint, which just consumes this generator to completion) always
produce a well-formed response. The stub text itself carries no label — callers surface
that this is offline/fallback output via `QueryResponse.answer_mode` /
`AnswerResultEvent.answer_mode` (see app/schemas/query.py) instead, so it's never presented
as a real model output while keeping the rendered answer text clean.

Langfuse observability (STRATEGY.md §8): the real Azure OpenAI path is wrapped in a
Langfuse generation span (tracing + token-usage-based cost), and its system prompt is
fetched from Langfuse Prompt Management with `_SYSTEM_PROMPT` below as the local fallback
constant — see `app/core/observability.py`. Both are no-ops when Langfuse isn't
configured, so this module's offline-safety story is unchanged.
"""

import re
from collections.abc import Iterator
from typing import Any

from app.config import Settings
from app.core import observability

_SYSTEM_PROMPT = """You are ResearchHub's research assistant. Answer ONLY using the \
provided context chunks below; never use outside/parametric knowledge for factual \
claims. Every factual sentence must be traceable to one of the provided chunks. Write \
a thorough, well-explained answer: synthesize and connect the relevant details across \
all provided chunks rather than a one-line summary, explain the reasoning/mechanism \
where the context supports it, and be precise about numbers. Do not pad with \
information the context doesn't support, and do not repeat the question back."""

_SYSTEM_PROMPT_NAME = "researchhub-system-prompt"


_STOPWORDS = {
    "a",
    "an",
    "and",
    "has",
    "have",
    "is",
    "method",
    "the",
    "to",
    "usage",
    "what",
    "which",
    "with",
}


def _best_stub_context(query: str, context_chunks: list[str]) -> str:
    query_terms = {
        token
        for token in re.findall(r"[a-z0-9]+", query.lower())
        if token not in _STOPWORDS and len(token) > 2
    }
    if not query_terms:
        return context_chunks[0]

    def score(chunk: str) -> int:
        chunk_lower = chunk.lower()
        overlap = sum(chunk_lower.count(term) for term in query_terms)
        table_bonus = 20 if "\t" in chunk else 0
        return overlap + table_bonus

    return max(context_chunks, key=score)


def _stub_tokens(query: str, context_chunks: list[str]) -> Iterator[str]:
    """Deterministic offline fallback: a short templated synthesis of the retrieved
    chunk text, chunked into a handful of "tokens" to still exercise the SSE `token`
    event stream. Unlabeled here — `answer_mode` is what tells callers this is a
    fallback, not the answer text (see module docstring).
    """
    if context_chunks:
        snippet = _best_stub_context(query, context_chunks)[:280].rstrip()
        body = f"Based on the retrieved context: {snippet}..."
    else:
        body = "No relevant context was retrieved for this query."
    words = body.split(" ")
    # Yield in small groups so the stream still emits multiple `token` events, matching
    # the shape of a real streamed completion.
    for i in range(0, len(words), 4):
        yield " ".join(words[i : i + 4]) + " "


def _apply_skill_instructions(system_prompt: str, skill_instructions: list[str]) -> str:
    """specs/004-graphite-workspace-redesign: a chat's attached Skills' instructions are
    appended to the base system prompt, most-recently-attached last. Only affects the
    real Azure OpenAI path — the offline stub below never consults the system prompt at
    all (it deterministically echoes retrieved context), so there is nothing honest to
    "apply" an instruction to when Azure OpenAI isn't configured.
    """
    if not skill_instructions:
        return system_prompt
    extra = "\n\n".join(
        f"Additional instruction from an attached Skill: {instruction}"
        for instruction in skill_instructions
    )
    return f"{system_prompt}\n\n{extra}"


def _create_stream(client: Any, settings: Settings, system_prompt: str, context: str, query: str):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
    ]
    kwargs: dict[str, Any] = dict(
        model=settings.azure_openai_chat_deployment,
        # Reasoning-style chat deployments (gpt-5-mini, o-series) spend part of this
        # budget on hidden reasoning tokens before any visible content — the same model
        # family whose quirks are documented in citation_grounding.py's temperature
        # comment. 1024 was tuned for gpt-4o-mini-style deployments and left a reasoning
        # deployment nothing to answer with, silently producing an empty stream (no
        # exception, so the stub fallback below never triggered).
        max_completion_tokens=4096,
        stream=True,
        messages=messages,
    )
    if settings.has_langfuse:
        # Best-effort: only Langfuse cost tracking needs per-token usage, and some Azure
        # OpenAI API versions reject `stream_options`. Failing here must not fall back to
        # the offline stub (that would wrongly turn a tracing nicety into a broken real
        # answer) — just retry the same call without it.
        try:
            return client.chat.completions.create(**kwargs, stream_options={"include_usage": True})
        except Exception:  # noqa: BLE001
            pass
    return client.chat.completions.create(**kwargs)


def _azure_openai_tokens(
    query: str,
    context_chunks: list[str],
    settings: Settings,
    skill_instructions: list[str],
) -> Iterator[str]:
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    context = "\n\n".join(f"[chunk {i}] {c}" for i, c in enumerate(context_chunks))
    system_prompt = observability.get_prompt(settings, _SYSTEM_PROMPT_NAME, _SYSTEM_PROMPT)
    system_prompt = _apply_skill_instructions(system_prompt, skill_instructions)
    try:
        with observability.generation_span(
            settings,
            name="synthesize-answer",
            model=settings.azure_openai_chat_deployment,
            input_payload={"query": query, "context_chunk_count": len(context_chunks)},
        ) as generation:
            stream = _create_stream(client, settings, system_prompt, context, query)
            full_text: list[str] = []
            for chunk in stream:
                if generation is not None and getattr(chunk, "usage", None):
                    generation.update(
                        usage_details={
                            "input": chunk.usage.prompt_tokens,
                            "output": chunk.usage.completion_tokens,
                        }
                    )
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    full_text.append(delta)
                    yield delta
            if generation is not None:
                generation.update(output="".join(full_text))
            if not full_text:
                # The call succeeded (no exception) but produced no visible content —
                # e.g. a reasoning-style deployment exhausting its token budget on
                # hidden reasoning tokens. Treat this the same as a failed call rather
                # than silently yielding nothing under `answer_mode: full_ai`.
                yield from _stub_tokens(query, context_chunks)
    except Exception:  # noqa: BLE001 - fall back rather than break the stream mid-flight
        yield from _stub_tokens(query, context_chunks)


def generate_tokens(
    query: str,
    context_chunks: list[str],
    settings: Settings,
    skill_instructions: list[str] | None = None,
) -> Iterator[str]:
    """Yield answer text incrementally. Real Azure OpenAI streaming when
    `settings.has_azure_openai`, otherwise the offline stub. `skill_instructions`
    (specs/004-graphite-workspace-redesign) are attached-Skill instructions applied to
    the real generation path only — see `_apply_skill_instructions`.
    """
    if settings.has_azure_openai:
        yield from _azure_openai_tokens(query, context_chunks, settings, skill_instructions or [])
    else:
        yield from _stub_tokens(query, context_chunks)
