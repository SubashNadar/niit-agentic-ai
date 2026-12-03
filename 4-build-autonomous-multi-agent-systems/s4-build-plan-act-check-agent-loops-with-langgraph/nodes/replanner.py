import json
from langchain_core.messages import SystemMessage, HumanMessage
from state.state import MarketResearchState
from llm import llm

MAX_REPLANS = 2


def replanning_node(state: MarketResearchState):
    """Generate an adjusted plan when a step fails verification."""
    plan = state.get("plan", [])
    current_step = state.get("current_step", 1)

    # Step 1 - Increment attempts
    replan_attempts = state.get("replan_attempts", 0) + 1

    # Step 2 - Check max attempts: give up on this step and move on
    if replan_attempts > MAX_REPLANS:
        updates = {"replan_attempts": 0, "needs_replanning": False}
        if current_step < len(plan):
            updates["current_step"] = current_step + 1
        else:
            updates["task_complete"] = True
        return updates

    # Step 3 - Get context
    failed_step = plan[current_step - 1]
    verification_status = state.get("verification_status", [])
    verification_info = verification_status[-1] if verification_status else {}
    execution_results = state.get("execution_results", [])
    last_result = execution_results[-1].get("result", "") if execution_results else ""

    # Step 4 - Build prompt
    system_prompt = """You are a market research planner revising a plan after a step failed verification.

Available tools:
- search_web: search the web for current information
- calculate: evaluate a mathematical expression

Return the FULL revised plan. Keep steps before the failed step unchanged, and replace the failed step
with a different approach (e.g. a simpler or rephrased search query). Adjust later steps if needed.
Use at most 5 steps, each with exactly one tool.

Respond with ONLY a JSON array in this format:
[{"step": 1, "action": "...", "tool": "search_web", "expected_output": "..."}]"""

    human_prompt = f"""Original plan:
{json.dumps(plan, indent=2)}

Failed step (step {current_step}):
Action: {failed_step.get("action", "")}
Tool: {failed_step.get("tool", "")}
Expected output: {failed_step.get("expected_output", "")}

Failure reason: {verification_info.get("reason", "Unknown")}

Execution result:
{str(last_result)[:500]}"""

    # Step 5 - Invoke LLM
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    # Step 6 - Parse plan
    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    try:
        revised_plan = json.loads(content)
        if isinstance(revised_plan, dict):
            revised_plan = revised_plan.get("plan", revised_plan.get("steps", []))

        # Step 7 - Normalize plan
        normalized_plan = []
        for i, item in enumerate(revised_plan, start=1):
            if isinstance(item, dict):
                normalized_plan.append({
                    "step": i,
                    "action": item.get("action", item.get("description", str(item))),
                    "tool": item.get("tool", "search_web"),
                    "expected_output": item.get("expected_output", "Relevant information"),
                })
            else:
                normalized_plan.append({
                    "step": i,
                    "action": str(item),
                    "tool": "search_web",
                    "expected_output": "Relevant information",
                })

        # A revised plan that no longer reaches the current step is unusable
        if len(normalized_plan) < current_step:
            raise json.JSONDecodeError("Revised plan too short", content, 0)

        # Step 8 - Update state
        return {
            "plan": normalized_plan[:5],
            "needs_replanning": False,
            "replan_attempts": replan_attempts,
        }

    # Step 9 - Handle error: retry the failed step with a simplified action
    except json.JSONDecodeError:
        simplified_plan = [dict(step) for step in plan]
        simplified_plan[current_step - 1]["action"] = (
            f"Search for general information about: {failed_step.get('action', '')}"
        )
        simplified_plan[current_step - 1]["tool"] = "search_web"
        return {
            "plan": simplified_plan,
            "needs_replanning": False,
            "replan_attempts": replan_attempts,
        }
