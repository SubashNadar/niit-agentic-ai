"""DB-free: Stage 1 regex short-circuit (STRATEGY.md §4)."""

from app.services.routing.heuristics import match_sql_heuristic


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
