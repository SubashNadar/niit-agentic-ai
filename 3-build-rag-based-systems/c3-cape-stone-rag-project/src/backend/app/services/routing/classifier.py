"""Stage 2 of query routing (STRATEGY.md §4): LLM structured-output classifier for
everything Stage 1's regex heuristics didn't catch.

Offline-safe: when Azure OpenAI is not configured, `classify()` falls back to a
documented keyword-heuristic classifier instead of raising or hanging. This is not a
silent degradation — the returned `RoutingDecision.reasoning` always says which path
produced it, and confidence is deliberately capped lower for the offline path so the
confidence gate in router.py is more likely to route ambiguous offline queries to
CLARIFY rather than let a keyword guess masquerade as a confident LLM decision.
"""

import json
import logging

from app.config import Settings
from app.services.routing.heuristics import RoutingDecision, RoutingEntities

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are the query router for ResearchHub, an academic-paper RAG \
system. Classify the user's query into exactly one route:
- RAG: conceptual/comparative/summarization questions (explain, compare, summarize, \
what methods do these papers use)
- SQL: metadata lookups (authors, year, venue, citation counts, list papers by X)
- HYBRID: needs both a metadata filter and conceptual synthesis (e.g. "summarize recent \
transformer-efficiency papers since 2023")
- CLARIFY: ambiguous, or clearly outside an academic-paper corpus

Respond with ONLY a JSON object matching this exact shape, no other text:
{"route": "RAG|SQL|HYBRID|CLARIFY", "confidence": 0.0-1.0, \
"entities": {"papers": [], "authors": [], "years": [], "topics": []}, \
"reasoning": "short justification"}"""

# Keyword sets for the offline fallback. Deliberately simple substring checks — this is
# the documented degraded path, not a second real classifier.
_CONCEPTUAL_WORDS = (
    "compare",
    "explain",
    "summarize",
    "summarise",
    "synthesize",
    "analyze",
    "analyse",
    "what methods",
    "how does",
    "why",
    "describe",
)
_METADATA_WORDS = (
    "author",
    "venue",
    "year",
    "citation",
    "cited",
    "doi",
    "published",
    "affiliation",
)


def _offline_classify(query: str) -> RoutingDecision:
    q = query.lower()
    has_conceptual = any(w in q for w in _CONCEPTUAL_WORDS)
    has_metadata = any(w in q for w in _METADATA_WORDS)

    if has_conceptual and has_metadata:
        route, confidence = "HYBRID", 0.65
    elif has_metadata:
        route, confidence = "SQL", 0.7
    elif has_conceptual:
        route, confidence = "RAG", 0.65
    else:
        # No clear signal either way — genuinely ambiguous without an LLM to reason
        # about it, so keep confidence low and let router.py's gate force CLARIFY.
        route, confidence = "RAG", 0.4

    return RoutingDecision(
        route=route,
        confidence=confidence,
        entities=RoutingEntities(),
        reasoning="offline keyword-heuristic classifier (Azure OpenAI not configured)",
    )


def _llm_classify(query: str, settings: Settings) -> RoutingDecision:
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    try:
        response = client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            max_completion_tokens=300,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
        )
        raw_text = response.choices[0].message.content or "{}"
        payload = json.loads(raw_text)
        return RoutingDecision(
            route=payload["route"],
            confidence=float(payload["confidence"]),
            entities=RoutingEntities(**payload.get("entities", {})),
            reasoning=payload.get("reasoning", "LLM classifier"),
        )
    except Exception:  # noqa: BLE001 - any LLM/parsing failure falls back offline
        logger.warning("Stage 2 LLM classification failed; falling back offline", exc_info=True)
        return _offline_classify(query)


def classify(query: str, settings: Settings) -> RoutingDecision:
    """Classify `query` into a RoutingDecision. Uses Azure OpenAI when
    `settings.has_azure_openai`, otherwise the offline keyword fallback.
    """
    if settings.has_azure_openai:
        return _llm_classify(query, settings)
    return _offline_classify(query)
