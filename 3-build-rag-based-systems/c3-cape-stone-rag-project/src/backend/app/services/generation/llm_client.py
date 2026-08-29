"""Thin LLM client wrapper for answer generation.

Offline-safe: when `ANTHROPIC_API_KEY` is absent, `generate_tokens()` yields a clearly-
labeled stub token stream built from the retrieved chunk text instead of raising or
hanging, so the SSE `/query/stream` endpoint (and the non-streaming `/query` endpoint,
which just consumes this generator to completion) always produce a well-formed response.
The stub is deterministic and openly says it's a stub — never presented as a real model
output.
"""

from collections.abc import Iterator

from app.config import Settings

_SYSTEM_PROMPT = """You are ResearchHub's research assistant. Answer ONLY using the \
provided context chunks below; never use outside/parametric knowledge for factual \
claims. Every factual sentence must be traceable to one of the provided chunks. Be \
concise and precise about numbers."""


def _stub_tokens(query: str, context_chunks: list[str]) -> Iterator[str]:
    """Deterministic offline fallback: a short templated synthesis of the retrieved
    chunk text, chunked into a handful of "tokens" to still exercise the SSE `token`
    event stream. Prefixed so it is unmistakably not a real generation.
    """
    if context_chunks:
        snippet = context_chunks[0][:280].rstrip()
        body = (
            f"[offline stub — no ANTHROPIC_API_KEY configured] Based on the retrieved "
            f"context: {snippet}..."
        )
    else:
        body = (
            "[offline stub — no ANTHROPIC_API_KEY configured] No relevant context was "
            "retrieved for this query."
        )
    words = body.split(" ")
    # Yield in small groups so the stream still emits multiple `token` events, matching
    # the shape of a real streamed completion.
    for i in range(0, len(words), 4):
        yield " ".join(words[i : i + 4]) + " "


def _anthropic_tokens(query: str, context_chunks: list[str], settings: Settings) -> Iterator[str]:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    context = "\n\n".join(f"[chunk {i}] {c}" for i, c in enumerate(context_chunks))
    try:
        with client.messages.stream(
            model="claude-3-5-haiku-latest",
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"}],
        ) as stream:
            yield from stream.text_stream
    except Exception:  # noqa: BLE001 - fall back rather than break the stream mid-flight
        yield from _stub_tokens(query, context_chunks)


def generate_tokens(query: str, context_chunks: list[str], settings: Settings) -> Iterator[str]:
    """Yield answer text incrementally. Real Anthropic streaming when
    `settings.has_anthropic_key`, otherwise the offline stub.
    """
    if settings.has_anthropic_key:
        yield from _anthropic_tokens(query, context_chunks, settings)
    else:
        yield from _stub_tokens(query, context_chunks)
