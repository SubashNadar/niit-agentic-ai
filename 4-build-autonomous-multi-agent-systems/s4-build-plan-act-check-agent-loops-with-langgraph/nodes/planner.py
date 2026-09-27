import json
from langchain_core.messages import SystemMessage, HumanMessage
from state.state import MarketResearchState
from llm import llm


def planning_node(state: MarketResearchState):
    """Generate a multi-step execution plan for market research."""
    # Step 1 - Extract request
    user_request = state["messages"][0].content

    # Step 2 - Build prompt
    system_prompt = """You are a market research planner. Decompose the user's research request into 3-5 concrete, executable steps.

Available tools:
- search_web: search the web for current information (market size, competitors, trends, news, pricing)
- calculate: evaluate a mathematical expression (growth rates, percentages, market share, CAGR)

Each step must use exactly one tool. Put search steps before any calculation that depends on their data.

Respond with ONLY a JSON array, no other text, in this format:
[
  {"step": 1, "action": "Search for ...", "tool": "search_web", "expected_output": "..."},
  {"step": 2, "action": "Calculate ...", "tool": "calculate", "expected_output": "..."}
]"""

    # Step 3 - Invoke LLM
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Research request: {user_request}"),
    ])

    # Step 4 - Parse JSON
    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    try:
        raw_plan = json.loads(content)
        if isinstance(raw_plan, dict):
            raw_plan = raw_plan.get("plan", raw_plan.get("steps", []))
    except json.JSONDecodeError:
        raw_plan = [
            {
                "step": 1,
                "action": f"Search for {user_request}",
                "tool": "search_web",
                "expected_output": "Relevant market research information",
            }
        ]

    # Step 5 - Normalize plan
    plan = []
    for i, item in enumerate(raw_plan, start=1):
        if isinstance(item, dict):
            plan.append({
                "step": i,
                "action": item.get("action", item.get("description", str(item))),
                "tool": item.get("tool", "search_web"),
                "expected_output": item.get("expected_output", "Relevant information"),
            })
        else:
            plan.append({
                "step": i,
                "action": str(item),
                "tool": "search_web",
                "expected_output": "Relevant information",
            })

    if not plan:
        plan = [{
            "step": 1,
            "action": f"Search for {user_request}",
            "tool": "search_web",
            "expected_output": "Relevant market research information",
        }]

    # Step 6 - Limit steps
    plan = plan[:5]

    # Step 7 & 8 - Update state
    return {
        "plan": plan,
        "current_step": 1,
        "task_complete": False,
        "needs_replanning": False,
        "replan_attempts": 0,
    }
