"""Graph nodes and building logic for the support agent with checkpointing."""

from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage
from schemas import SupportAgentState


def _last_human_message(state: SupportAgentState):
    for message in reversed(state.get("messages", [])):
        if isinstance(message, HumanMessage):
            return message
    return None


def greeting_node(state: SupportAgentState) -> dict:
    """Ask for user's name - sends initial greeting if this is the first interaction."""
    if state.get("user_name"):
        return {}

    return {
        "messages": [AIMessage(content="Hi! What's your name?")],
        "conversation_stage": "greeting",
    }


def identify_issue_node(state: SupportAgentState) -> dict:
    """Extract user name and ask for issue."""
    if state.get("user_name"):
        return {}

    last_human_message = _last_human_message(state)
    if last_human_message is None:
        return {}

    name = last_human_message.content.strip()
    return {
        "user_name": name,
        "messages": [AIMessage(content=f"Thanks, {name}! What issue are you experiencing today?")],
        "conversation_stage": "identifying",
    }


def resolve_node(state: SupportAgentState) -> dict:
    """Identify issue type and provide acknowledgment."""
    if state.get("issue_type"):
        return {}

    last_human_message = _last_human_message(state)
    if last_human_message is None:
        return {}

    content = last_human_message.content.lower()
    if "order" in content:
        issue_type = "order"
    elif "refund" in content:
        issue_type = "refund"
    else:
        issue_type = "other"

    return {
        "issue_type": issue_type,
        "messages": [AIMessage(content=f"Got it, this is a {issue_type} issue. We'll take care of it right away.")],
        "conversation_stage": "resolved",
    }


def build_graph(checkpointer=None):
    """Build and compile the support agent graph."""
    graph_builder = StateGraph(SupportAgentState)

    graph_builder.add_node("greeting", greeting_node)
    graph_builder.add_node("identify_issue", identify_issue_node)
    graph_builder.add_node("resolve", resolve_node)

    graph_builder.add_edge("greeting", "identify_issue")
    graph_builder.add_edge("identify_issue", "resolve")

    graph_builder.set_entry_point("greeting")
    graph_builder.set_finish_point("resolve")

    if checkpointer is None:
        checkpointer = MemorySaver()

    return graph_builder.compile(checkpointer=checkpointer)
