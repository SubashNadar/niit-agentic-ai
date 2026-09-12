"""DB-free: Stage 1 regex short-circuit (STRATEGY.md §4)."""

from app.config import Settings
from app.services.routing.heuristics import match_hybrid_heuristic, match_sql_heuristic
from app.services.routing.router import route_query


def test_how_many_papers_matches_sql() -> None:
    decision = match_sql_heuristic("How many papers were published in 2019?")
    assert decision is not None
    assert decision.route == "SQL"
    assert decision.confidence >= 0.9
    assert 2019 in decision.entities.years


def test_list_authors_matches_sql() -> None:
    decision = match_sql_heuristic("List all authors of the FlashAttention paper")
    assert decision is not None
    assert decision.route == "SQL"


def test_citation_count_matches_sql() -> None:
    decision = match_sql_heuristic("citation count for Attention Is All You Need")
    assert decision is not None
    assert decision.route == "SQL"


def test_conceptual_question_does_not_match_sql_heuristic() -> None:
    decision = match_sql_heuristic("Compare attention efficiency approaches across these papers")
    assert decision is None


def test_conceptual_year_filter_matches_hybrid() -> None:
    decision = match_hybrid_heuristic("Compare methods published in 2022")
    assert decision is not None
    assert decision.route == "HYBRID"
    assert decision.confidence >= 0.9
    assert decision.entities.years == [2022]


def test_hybrid_heuristic_prevents_llm_over_clarification(monkeypatch) -> None:
    def fake_classify(query: str, settings: Settings):  # noqa: ARG001
        raise AssertionError("classifier should not run for deterministic hybrid queries")

    monkeypatch.setattr("app.services.routing.classifier.classify", fake_classify)

    decision = route_query(
        "Compare methods published in 2022",
        Settings(azure_openai_api_key="token", azure_openai_endpoint="https://example.test"),
    )

    assert decision.route == "HYBRID"
