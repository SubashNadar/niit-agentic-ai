"""Planning-graph tests. Pure logic, no database or HTTP."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from event_planner import agents, manager
from event_planner.graph import EventPlanner
from event_planner.heuristics import build_agenda
from event_planner.models import AgentReport, EventBrief, Reflection


@pytest.fixture
def workshop() -> EventBrief:
    return EventBrief(
        event_type="AI workshop",
        objective="Hands-on introduction to agentic AI",
        attendees=200,
        budget_inr=50_000,
        duration_hours=6,
        city="Bengaluru",
    )


def test_offline_plan_is_ready_and_complete(workshop):
    bp = EventPlanner().plan(workshop)

    assert bp.status == "ready"
    assert set(bp.sections) == {"logistics", "budget", "marketing", "schedule", "risk"}
    assert bp.total_cost_inr <= workshop.budget_inr * 0.95
    assert bp.budget_remaining_inr == pytest.approx(workshop.budget_inr - bp.total_cost_inr)
    assert bp.schedule[0].startswith("09:00")
    assert bp.preparation_timeline
    assert bp.iterations == 0


def test_agenda_fills_the_event_window():
    assert build_agenda(8)[-1].endswith("17:00 Closing & wrap-up")
    assert build_agenda(6)[-1].endswith("15:00 Closing & wrap-up")
    assert any("Lunch break" in line for line in build_agenda(8))


def test_brief_validation_rejects_bad_input():
    with pytest.raises(ValidationError):
        EventBrief(event_type="workshop", objective="A useful objective", attendees=0, budget_inr=1000)
    with pytest.raises(ValidationError):
        EventBrief(event_type="workshop", objective="A useful objective", attendees=10, budget_inr=1000, duration_hours=1)


def test_reflection_loop_revises_then_gives_up(workshop, monkeypatch):
    """Specialists that overspend trigger revisions until the limit, then the plan reports needs_revision."""

    class OverspendingLLM:
        def with_structured_output(self, schema):
            self.schema = schema
            return self

        def invoke(self, _messages):
            if self.schema is Reflection:
                return Reflection(approved=True, issues=[])
            return AgentReport(role="logistics", summary="Too expensive", estimated_cost_inr=1_000_000)

    monkeypatch.setattr(agents, "get_llm", lambda *a, **k: OverspendingLLM())
    monkeypatch.setattr(manager, "get_llm", lambda *a, **k: OverspendingLLM())
    monkeypatch.setenv("MAX_REFLECTIONS", "2")

    bp = EventPlanner().plan(workshop)

    assert bp.status == "needs_revision"
    assert bp.iterations == 2
    assert any("exceeds budget" in c for c in bp.conflicts)


def test_money_is_formatted_with_indian_grouping():
    from event_planner.money import inr

    assert inr(500000) == "₹5,00,000"
    assert inr(12345678) == "₹1,23,45,678"
    assert inr(999) == "₹999"
