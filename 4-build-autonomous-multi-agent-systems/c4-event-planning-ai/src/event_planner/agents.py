"""Specialist agents. Each one turns the brief into an AgentReport.

An LLM is used when one is configured. Any provider error, or a missing key,
falls back to the deterministic heuristics so the run still completes.
"""

from __future__ import annotations

import json
import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from .heuristics import SHARES, heuristic_report
from .llm import get_llm
from .models import AgentReport, EventBrief, Role
from .state import SpecialistInput

log = logging.getLogger(__name__)

ROLE_PROMPTS: dict[str, str] = {
    "logistics": "You are the Logistics Planning Agent. Plan venue, capacity, catering, equipment, and vendors.",
    "budget": "You are the Budget & Finance Agent. Allocate the budget across roles, hold a reserve, and flag overspend.",
    "marketing": "You are the Marketing & Promotion Agent. Plan promotion channels and the registration funnel to hit attendance.",
    "schedule": "You are the Schedule Coordination Agent. Build a conflict-free agenda that fits the duration.",
    "risk": "You are the Risk & Operations Agent. Identify execution risks, with mitigations and on-site contingencies.",
}


def _llm_report(llm: BaseChatModel, role: Role, brief: EventBrief, ceiling: float, feedback: list[str]) -> AgentReport:
    allowed = ceiling * SHARES[role]
    system = SystemMessage(
        content=(
            f"{ROLE_PROMPTS[role]}\n"
            f"Return an AgentReport with role='{role}'. Keep estimated_cost_inr at or below {allowed:,.2f} INR. "
            "Be concrete: quantities, dates relative to the event (T-minus weeks), and named risks."
        )
    )
    payload = {
        "brief": brief.model_dump(),
        "total_cost_ceiling_inr": ceiling,
        "feedback_to_address": feedback,
    }
    report = llm.with_structured_output(AgentReport).invoke(
        [system, HumanMessage(content=json.dumps(payload, default=str))]
    )
    report.role = role
    return report


def specialist_node(state: SpecialistInput) -> dict:
    role: Role = state["role"]  # type: ignore[assignment]
    brief = EventBrief.model_validate(state["brief"])
    ceiling = state["cost_ceiling"]
    feedback = state.get("feedback", [])

    report: AgentReport | None = None
    llm = get_llm()
    if llm is not None:
        try:
            report = _llm_report(llm, role, brief, ceiling, feedback)
        except Exception:  # any provider failure degrades to heuristics
            log.exception("LLM call failed for %s; using heuristic report", role)
    if report is None:
        report = heuristic_report(role, brief, ceiling, feedback)
    return {"reports": {role: report.model_dump()}}
