"""LangGraph wiring and the EventPlanner facade used by the service layer.

    START -> plan -> (fan-out) specialist x5 -> reconcile -> reflect
                                                              |
                         approved or max revisions <----------+---- not approved
                              |                                       |
                          synthesize -> END                    revise -> (fan-out) specialist ...

The graph is stateless. Plans are persisted by the service layer, so any
API instance can serve any request.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import specialist_node
from .manager import fan_out, plan_node, reconcile_node, reflect_node, revise_node, route_after_reflect, synthesize_node
from .models import Blueprint, EventBrief
from .state import PlanState


def build_graph():
    builder = StateGraph(PlanState)
    builder.add_node("plan", plan_node)
    builder.add_node("specialist", specialist_node)
    builder.add_node("reconcile", reconcile_node)
    builder.add_node("reflect", reflect_node)
    builder.add_node("revise", revise_node)
    builder.add_node("synthesize", synthesize_node)

    builder.add_edge(START, "plan")
    builder.add_conditional_edges("plan", fan_out, ["specialist"])
    builder.add_edge("specialist", "reconcile")
    builder.add_edge("reconcile", "reflect")
    builder.add_conditional_edges("reflect", route_after_reflect, ["revise", "synthesize"])
    builder.add_conditional_edges("revise", fan_out, ["specialist"])
    builder.add_edge("synthesize", END)
    return builder.compile()


class EventPlanner:
    """Runs the planning graph for one brief and returns the blueprint."""

    def __init__(self) -> None:
        self.graph = build_graph()

    def plan(self, brief: EventBrief) -> Blueprint:
        result = self.graph.invoke({"brief": brief.model_dump()})
        return Blueprint.model_validate(result["blueprint"])
