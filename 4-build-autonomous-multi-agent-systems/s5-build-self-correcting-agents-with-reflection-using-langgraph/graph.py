from langgraph.graph import StateGraph, END
from state import DocumentationReflectionState
from nodes.generation import generation_node
from nodes.reflection import reflection_node
from routing import should_continue


def build_graph():
    """Build and compile the documentation reflection graph."""
    workflow = StateGraph(DocumentationReflectionState)

    workflow.add_node("generator", generation_node)
    workflow.add_node("reflector", reflection_node)

    workflow.set_entry_point("generator")
    workflow.add_edge("generator", "reflector")

    workflow.add_conditional_edges(
        "reflector",
        should_continue,
        {
            "refine": "reflector",
            "approve": END,
        },
    )

    return workflow.compile()
