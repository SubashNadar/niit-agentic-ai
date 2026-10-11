"""Event Manager: delegation, conflict reconciliation, reflection, and synthesis."""

from __future__ import annotations

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import Send

from .config import Settings
from .heuristics import SHARES
from .llm import get_llm
from .models import ROLES, AgentReport, Blueprint, EventBrief, Reflection
from .money import inr
from .state import PlanState

log = logging.getLogger(__name__)

HEADROOM = 0.95  # plan against 95% of the budget, keeping 5% slack
TIGHTEN = 0.90  # each revision cuts the cost ceiling by 10%


def plan_node(state: PlanState) -> dict:
    brief = EventBrief.model_validate(state["brief"])
    return {
        "cost_ceiling": round(brief.budget_inr * HEADROOM, 2),
        "iteration": 0,
        "feedback": [],
        "conflicts": [],
    }


def fan_out(state: PlanState) -> list[Send]:
    """Delegate: one parallel specialist task per role."""
    return [
        Send(
            "specialist",
            {
                "role": role,
                "brief": state["brief"],
                "cost_ceiling": state["cost_ceiling"],
                "feedback": state.get("feedback", []),
            },
        )
        for role in ROLES
    ]


def reconcile_node(state: PlanState) -> dict:
    """Deterministic checks for conflicts and dependencies between reports."""
    brief = EventBrief.model_validate(state["brief"])
    ceiling = state["cost_ceiling"]
    reports = {role: AgentReport.model_validate(data) for role, data in state["reports"].items()}

    conflicts: list[str] = []
    missing = [role for role in ROLES if role not in reports]
    if missing:
        conflicts.append(f"Missing reports from: {', '.join(missing)}")

    total = sum(report.estimated_cost_inr for report in reports.values())
    if total > brief.budget_inr:
        conflicts.append(f"Estimated spend {inr(total)} exceeds budget {inr(brief.budget_inr)}")

    for role, report in reports.items():
        allowance = ceiling * SHARES[role]
        if report.estimated_cost_inr > allowance + 0.01:
            conflicts.append(
                f"{role} estimates {inr(report.estimated_cost_inr)}, above its {inr(allowance)} allowance"
            )

    # Dependency: the schedule must exist before the preparation timeline can be trusted.
    if "schedule" in reports and not reports["schedule"].timeline:
        conflicts.append("Schedule agent produced no agenda; preparation dependencies are unresolved")

    feedback = [f"Resolve: {c}" for c in conflicts]
    return {"conflicts": conflicts, "feedback": feedback}


def reflect_node(state: PlanState) -> dict:
    """Reflection: review the draft. Deterministic checks are always applied; the LLM reviewer is optional."""
    issues = list(state.get("conflicts", []))
    approved = not issues

    llm = get_llm()
    if llm is not None:
        try:
            brief = EventBrief.model_validate(state["brief"])
            review = llm.with_structured_output(Reflection).invoke(
                [
                    SystemMessage(
                        content=(
                            "You are the event manager reviewing a draft plan. Approve only if every role's plan is "
                            "consistent with the budget and the schedule. List concrete, actionable issues."
                        )
                    ),
                    HumanMessage(
                        content=json.dumps(
                            {"brief": brief.model_dump(), "reports": state["reports"]}, default=str
                        )
                    ),
                ]
            )
            approved = approved and review.approved
            issues += review.issues
        except Exception:
            log.exception("Reflection LLM failed; using deterministic checks only")

    return {"reflection": Reflection(approved=approved, issues=issues).model_dump()}


def route_after_reflect(state: PlanState) -> str:
    if state["reflection"]["approved"]:
        return "synthesize"
    if state.get("iteration", 0) >= Settings.from_env().max_reflections:
        return "synthesize"
    return "revise"


def revise_node(state: PlanState) -> dict:
    issues = state["reflection"]["issues"]
    return {
        "iteration": state.get("iteration", 0) + 1,
        "cost_ceiling": round(state["cost_ceiling"] * TIGHTEN, 2),
        "feedback": [*issues, "Tighten costs to the new ceiling"],
    }


def _strategy(brief: EventBrief, total: float, risks: list[str]) -> str:
    share = total / brief.budget_inr * 100
    focus = risks[0] if risks else "none identified"
    return (
        f"Run a {brief.duration_hours:g}-hour {brief.event_type} for {brief.attendees} attendees. "
        f"Planned spend is {inr(total)} ({share:.0f}% of {inr(brief.budget_inr)}), with the rest held as "
        f"contingency. Top risk to watch: {focus}."
    )


def synthesize_node(state: PlanState) -> dict:
    brief = EventBrief.model_validate(state["brief"])
    reports = {role: AgentReport.model_validate(data) for role, data in state["reports"].items()}
    reflection = Reflection.model_validate(state["reflection"])

    allocation = {role: round(report.estimated_cost_inr, 2) for role, report in reports.items()}
    total = round(sum(allocation.values()), 2)
    schedule = reports["schedule"].timeline if "schedule" in reports else []
    preparation = [
        f"[{role}] {item}" for role in ROLES if role in reports and role != "schedule" for item in reports[role].timeline
    ]
    risks = [f"[{role}] {item}" for role in ROLES if role in reports for item in reports[role].risks]

    if not reflection.approved:
        status = "needs_revision"
    elif reflection.issues:
        status = "ready_with_warnings"
    else:
        status = "ready"

    blueprint = Blueprint(
        status=status,
        brief=brief,
        strategy=_strategy(brief, total, risks),
        budget_allocation=allocation,
        total_cost_inr=total,
        budget_remaining_inr=round(brief.budget_inr - total, 2),
        schedule=schedule,
        preparation_timeline=preparation,
        risks=risks,
        conflicts=reflection.issues,
        iterations=state.get("iteration", 0),
        sections=reports,
    )
    return {"blueprint": blueprint.model_dump()}
