"""Orchestrates the two-stage routing flow (STRATEGY.md §4): Stage 1 regex short-
circuit -> Stage 2 LLM/offline classifier -> confidence gate.

The confidence gate is a safety mechanism (constitution.md Principle V), not a tunable
knob: any decision below `settings.routing_confidence_gate` is forced to CLARIFY
regardless of the predicted route, because a confidently-wrong route produces a
confidently-wrong answer — worse than asking a follow-up question.
"""

from app.config import Settings
from app.services.routing import classifier as classifier_module
from app.services.routing.heuristics import (
    RoutingDecision,
    match_hybrid_heuristic,
    match_sql_heuristic,
)


def route_query(
    query: str, settings: Settings, *, allow_low_confidence_rag: bool = False
) -> RoutingDecision:
    decision = match_sql_heuristic(query)
    if decision is None:
        decision = match_hybrid_heuristic(query)
    if decision is None:
        decision = classifier_module.classify(query, settings)

    if decision.confidence < settings.routing_confidence_gate and decision.route != "CLARIFY":
        if allow_low_confidence_rag and decision.route == "RAG":
            return RoutingDecision(
                route="RAG",
                confidence=settings.routing_confidence_gate,
                entities=decision.entities,
                reasoning=(
                    f"{decision.reasoning}; low-confidence RAG allowed because the "
                    "request has session-upload context."
                ),
            )
        return RoutingDecision(
            route="CLARIFY",
            confidence=decision.confidence,
            entities=decision.entities,
            reasoning=(
                f"Confidence {decision.confidence:.2f} below gate "
                f"{settings.routing_confidence_gate:.2f} for predicted route "
                f"{decision.route}; forcing CLARIFY rather than guessing."
            ),
        )
    return decision
