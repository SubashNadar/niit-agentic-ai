from langchain_core.messages import HumanMessage, ToolMessage
from state.state import MarketResearchState
from llm import llm_with_tools
from tools.tools import search_web, calculate

TOOLS = {"search_web": search_web, "calculate": calculate}


def execution_node(state: MarketResearchState):
    """Execute the current step from the plan.

    messages and execution_results use an operator.add reducer, so only
    the new items are returned for them.
    """
    plan = state.get("plan", [])
    current_step = state.get("current_step", 1)

    # Step 1 - Safety check
    if not plan or current_step > len(plan):
        return {"task_complete": True}

    # Step 2 - Get step info
    step_info = plan[current_step - 1]
    action = step_info.get("action", "")
    tool_name = step_info.get("tool", "search_web")

    # Step 3 - Create message
    exec_message = f"Execute this step: {action} using {tool_name}"

    # Step 4 - Invoke LLM
    response = llm_with_tools.invoke(
        state["messages"] + [HumanMessage(content=exec_message)]
    )

    # Step 5 - Add response to messages
    new_messages = [response]

    # Step 6 - Handle no tool call
    if not response.tool_calls:
        return {
            "messages": new_messages,
            "execution_results": [
                {"step": current_step, "action": action, "result": response.content}
            ],
        }

    # Step 7 - Execute tool
    tool_call = response.tool_calls[0]
    tool = TOOLS.get(tool_call["name"])
    if tool is None:
        result = f"Unknown tool: {tool_call['name']}"
    else:
        result = tool.invoke(tool_call["args"])

    # Step 8 - Store result
    execution_result = {"step": current_step, "action": action, "result": result}

    # Step 9 - Add ToolMessage (every tool call needs a reply, or the next LLM call is rejected)
    new_messages.append(ToolMessage(content=result, tool_call_id=tool_call["id"]))
    for extra_call in response.tool_calls[1:]:
        new_messages.append(ToolMessage(
            content="Skipped: only one tool call is executed per step.",
            tool_call_id=extra_call["id"],
        ))

    # Step 10 - Return state
    return {"messages": new_messages, "execution_results": [execution_result]}
