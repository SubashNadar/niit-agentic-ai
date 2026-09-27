from langgraph.graph import StateGraph, END
from state.state import MarketResearchState
from nodes.planner import planning_node
from nodes.executor import execution_node
from nodes.verifier import verification_node
from nodes.replanner import replanning_node

MAX_STEPS = 10  # Safety limit for total execution steps


def should_continue(state: MarketResearchState) -> str:
    """Route based on state to determine next action."""
    # Step 1 - Check complete
    if state.get("task_complete", False):
        return "complete"

    # Step 2 - Check max steps
    if state.get("current_step", 1) > MAX_STEPS:
        state["task_complete"] = True
        return "complete"

    # Step 3 - Check replanning
    if state.get("needs_replanning", False):
        return "replan"

    # Step 4 - Return execute
    return "execute"


# Step 1 - Create workflow
workflow = StateGraph(MarketResearchState)

# Step 2 - Add nodes
workflow.add_node("planner", planning_node)
workflow.add_node("executor", execution_node)
workflow.add_node("verifier", verification_node)
workflow.add_node("replanner", replanning_node)

# Step 3 - Set entry point
workflow.set_entry_point("planner")

# Step 4 - Add edges
workflow.add_edge("planner", "executor")
workflow.add_edge("executor", "verifier")
workflow.add_edge("replanner", "executor")

# Step 5 - Add conditional edges
workflow.add_conditional_edges(
    "verifier",
    should_continue,
    {
        "execute": "executor",
        "replan": "replanner",
        "complete": END,
    },
)

# Step 6 - Compile
app_graph = workflow.compile()
