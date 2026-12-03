import os
import logging
import uvicorn
from fastapi import FastAPI
from langgraph.graph import StateGraph, END
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage, ToolMessage, SystemMessage
from dotenv import load_dotenv

from state import CustomerSupportState
from tools import get_account_info, calculate
from prompts import REASONING_PROMPT

load_dotenv()

# Configure logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Multi-Tool Banking Customer Support ReAct Agent ", description="A customer support agent that uses tools to answer customer queries")

# Initialize LLM with tools
llm = AzureChatOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    model=os.getenv("AZURE_OPENAI_MODEL", "gpt-4o-mini"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    temperature=0,
).bind_tools([get_account_info, calculate])

MAX_ITERATIONS = 6

# ---------------- Reasoning Node ----------------
def reasoning_node(state: CustomerSupportState):
    """
    Reasoning node that decides next action or provides final answer.
    """
    prompt = REASONING_PROMPT.format(
        thought_history=state["thought_history"],
        action_log=state["action_log"],
        observation_results=state["observation_results"],
    )

    messages = list(state["messages"])
    messages = [SystemMessage(content=prompt)] + messages

    response = llm.invoke(messages)
    content = response.content or ""

    if content.strip().startswith("THOUGHT"):
        thought = content.strip().replace("THOUGHT:", "", 1).strip()
        if "\n" in thought:
            thought = thought.split("\n")[0].strip()
        state["thought_history"].append(thought)
        logger.info(f"THOUGHT: {thought}")

    if "FINAL ANSWER" in content:
        state["task_complete"] = True

    return {"messages": [response]}

# ---------------- Tool Execution Node ----------------
def tool_execution_node(state: CustomerSupportState):
    """
    Execute the selected tool(s) and return the observations.
    """
    last_message = state["messages"][-1]
    if not getattr(last_message, "tool_calls", None):
        return {"messages": []}

    tool_messages = []
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]

        action = {"tool": tool_name, "input": tool_args}
        state["action_log"].append(action)
        logger.info(f"ACTION: {action}")

        if tool_name == "get_account_info":
            result = get_account_info.invoke(tool_args)
        elif tool_name == "calculate":
            result = calculate.invoke(tool_args)
        else:
            result = f"Unknown tool: {tool_name}"

        state["observation_results"].append(result)
        logger.info(f"OBSERVATION: {result}")

        tool_messages.append(ToolMessage(content=result, tool_call_id=tool_call["id"]))

    return {"messages": tool_messages}

# ---------------- Loop Condition ----------------
def should_continue(state: CustomerSupportState) -> str:
    """
    Decide if agent should continue reasoning or finish.

    Returns:
        "continue" if tool call detected, "end" if final answer or max iterations
    """
    if state.get("task_complete"):
        return "end"

    last_message = state["messages"][-1]

    if "FINAL ANSWER" in (last_message.content or ""):
        return "end"

    if getattr(last_message, "tool_calls", None):
        if len(state["action_log"]) >= MAX_ITERATIONS:
            logger.warning("Max iterations reached, stopping agent loop.")
            return "end"
        return "continue"

    if isinstance(last_message, ToolMessage):
        return "continue"

    return "end"

# ---------------- Build Graph ----------------
graph = StateGraph(CustomerSupportState)
graph.add_node("reasoning", reasoning_node)
graph.add_node("tool_execution", tool_execution_node)
graph.set_entry_point("reasoning")
graph.add_conditional_edges(
    "reasoning",
    should_continue,
    {
        "continue": "tool_execution",
        "end": END,
    },
)
graph.add_edge("tool_execution", "reasoning")
react_graph = graph.compile()

# ---------------- API ----------------
@app.post("/support/query")
def support_query(query: str):
    """
    Handle customer support queries through the ReAct agent.

    Returns only the final answer. Thoughts, actions, and observations are logged to the terminal.
    """
    logger.info(f"QUERY: {query}")

    initial_state = {
        "messages": [HumanMessage(content=query)],
        "thought_history": [],
        "action_log": [],
        "observation_results": [],
        "task_complete": False,
    }

    result = react_graph.invoke(initial_state)

    final_answer = None
    for message in reversed(result["messages"]):
        content = message.content or ""
        if "FINAL ANSWER" in content:
            answer = content.split("FINAL ANSWER", 1)[1].lstrip(":").strip()
            lines = [
                line for line in answer.splitlines()
                if not line.strip().startswith(("THOUGHT:", "ACTION:"))
            ]
            final_answer = "\n".join(lines).strip()
            break

    if final_answer is None:
        final_answer = result["messages"][-1].content

    logger.info(f"FINAL ANSWER: {final_answer}")
    return {"answer": final_answer}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
