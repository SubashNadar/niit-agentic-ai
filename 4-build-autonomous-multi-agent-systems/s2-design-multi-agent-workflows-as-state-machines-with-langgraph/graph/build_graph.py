from langgraph.graph import StateGraph, END

from state.loan_state import LoanApplicationState
from nodes.triage_agent import triage_agent
from nodes.home_loan_reviewer import home_loan_reviewer
from nodes.credit_score_reviewer import credit_score_reviewer
from nodes.property_assessor import property_assessor
from nodes.personal_loan_reviewer import personal_loan_reviewer
from nodes.auto_loan_reviewer import auto_loan_reviewer
from nodes.final_aggregator import final_aggregator
from routing.route_loan_type import route_loan_type


def build_graph():
    """
    Builds the LangGraph workflow for loan application assessment.

    - triage_agent routes conditionally to the home / personal / auto reviewer.
    - home_loan_reviewer fans out to credit_score_reviewer and property_assessor
      in parallel; both join at final_aggregator.
    - personal_loan_reviewer and auto_loan_reviewer go straight to final_aggregator.
    - final_aggregator ends the workflow.
    """
    builder = StateGraph(LoanApplicationState)

    builder.add_node("triage_agent", triage_agent)
    builder.add_node("home_loan_reviewer", home_loan_reviewer)
    builder.add_node("credit_score_reviewer", credit_score_reviewer)
    builder.add_node("property_assessor", property_assessor)
    builder.add_node("personal_loan_reviewer", personal_loan_reviewer)
    builder.add_node("auto_loan_reviewer", auto_loan_reviewer)
    builder.add_node("final_aggregator", final_aggregator)

    builder.set_entry_point("triage_agent")

    builder.add_conditional_edges(
        "triage_agent",
        route_loan_type,
        {
            "home_loan_reviewer": "home_loan_reviewer",
            "personal_loan_reviewer": "personal_loan_reviewer",
            "auto_loan_reviewer": "auto_loan_reviewer",
            "final_aggregator": "final_aggregator",
        },
    )

    # Fan-out: separate edges so both reviewers run in parallel
    builder.add_edge("home_loan_reviewer", "credit_score_reviewer")
    builder.add_edge("home_loan_reviewer", "property_assessor")

    # Fan-in: wait for both parallel branches before aggregating
    builder.add_edge(["credit_score_reviewer", "property_assessor"], "final_aggregator")

    builder.add_edge("personal_loan_reviewer", "final_aggregator")
    builder.add_edge("auto_loan_reviewer", "final_aggregator")

    builder.add_edge("final_aggregator", END)

    return builder.compile()
