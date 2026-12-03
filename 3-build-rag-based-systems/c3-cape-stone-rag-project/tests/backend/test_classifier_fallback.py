"""DB-free: Stage 2 classifier's offline keyword fallback path (no Azure OpenAI config).

Verifies the constitution's "offline-safe by default" constraint: classify() must never
raise and must return a well-formed RoutingDecision even with zero API keys configured.
"""

from app.config import Settings
from app.services.routing.classifier import classify


def _offline_settings() -> Settings:
    return Settings(azure_openai_api_key=None, azure_openai_endpoint=None)


def test_offline_classify_never_raises_and_returns_decision() -> None:
    settings = _offline_settings()
    decision = classify("Compare attention efficiency approaches across these papers", settings)
    assert decision.route in ("RAG", "SQL", "HYBRID", "CLARIFY")
    assert 0.0 <= decision.confidence <= 1.0
    assert "offline" in decision.reasoning.lower()


def test_offline_classify_detects_conceptual_query_as_rag() -> None:
    settings = _offline_settings()
    decision = classify("Explain how flash attention improves memory efficiency", settings)
    assert decision.route == "RAG"


def test_offline_classify_detects_mixed_query_as_hybrid() -> None:
    settings = _offline_settings()
    decision = classify("Compare papers by author since a given year citation count", settings)
    assert decision.route == "HYBRID"


def test_offline_classify_ambiguous_query_has_low_confidence() -> None:
    settings = _offline_settings()
    decision = classify("asdf qwerty", settings)
    assert decision.confidence < settings.routing_confidence_gate
