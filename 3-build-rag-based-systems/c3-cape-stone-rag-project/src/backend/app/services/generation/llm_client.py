"""Thin LLM client wrapper for answer generation.

Offline-safe: when Azure OpenAI isn't configured (`settings.has_azure_openai` is False),
`generate_tokens()` yields a clearly-labeled stub token stream built from the retrieved
chunk text instead of raising or hanging, so the SSE `/query/stream` endpoint (and the
non-streaming `/query` endpoint, which just consumes this generator to completion) always
produce a well-formed response. The stub is deterministic and openly says it's a stub —
never presented as a real model output.
"""

import re
from collections.abc import Iterator

from app.config import Settings

_SYSTEM_PROMPT = """You are ResearchHub's research assistant. Answer ONLY using the \
provided context chunks below; never use outside/parametric knowledge for factual \
claims. Every factual sentence must be traceable to one of the provided chunks. Be \
concise and precise about numbers."""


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
    event stream. Prefixed so it is unmistakably not a real generation.
    """
    if context_chunks:
        snippet = _best_stub_context(query, context_chunks)[:280].rstrip()
        body = (
            f"[offline stub — Azure OpenAI not configured] Based on the retrieved "
            f"context: {snippet}..."
        )
    else:
        body = (
            "[offline stub — Azure OpenAI not configured] No relevant context was "
            "retrieved for this query."
        )
    words = body.split(" ")
    # Yield in small groups so the stream still emits multiple `token` events, matching
    # the shape of a real streamed completion.
    for i in range(0, len(words), 4):
        yield " ".join(words[i : i + 4]) + " "


def _azure_openai_tokens(
    query: str, context_chunks: list[str], settings: Settings
) -> Iterator[str]:
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    context = "\n\n".join(f"[chunk {i}] {c}" for i, c in enumerate(context_chunks))
    try:
        stream = client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            max_completion_tokens=1024,
            stream=True,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
            ],
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception:  # noqa: BLE001 - fall back rather than break the stream mid-flight
        yield from _stub_tokens(query, context_chunks)


def generate_tokens(query: str, context_chunks: list[str], settings: Settings) -> Iterator[str]:
    """Yield answer text incrementally. Real Azure OpenAI streaming when
    `settings.has_azure_openai`, otherwise the offline stub.
    """
    if settings.has_azure_openai:
        yield from _azure_openai_tokens(query, context_chunks, settings)
    else:
        yield from _stub_tokens(query, context_chunks)
