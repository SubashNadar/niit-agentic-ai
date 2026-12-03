import json
from langchain_core.messages import SystemMessage, HumanMessage
from state.state import MarketResearchState
from llm import llm


def verification_node(state: MarketResearchState):
    """Verify if the executed step met success criteria."""
    plan = state.get("plan", [])
    current_step = state.get("current_step", 1)
    execution_results = state.get("execution_results", [])

    # Step 1 - Safety checks
    if not execution_results or current_step > len(plan):
        return {"task_complete": True}

    # Step 2 - Get info
    step_info = plan[current_step - 1]
    last_result = execution_results[-1]

    # Step 3 - Build prompt
    system_prompt = """You are a verification agent for market research. Decide whether an executed step achieved its expected output.

PASS if the result contains relevant, usable information for the step, even if partial.
FAIL if the result is an error, empty, "No results found", or unrelated to the step.

Respond with ONLY JSON in this format:
{"status": "PASS" or "FAIL", "reason": "short explanation"}"""

    human_prompt = f"""Step action: {step_info.get("action", "")}
Expected output: {step_info.get("expected_output", "")}

Actual result:
{str(last_result.get("result", ""))[:2000]}"""

    # Step 4 - Invoke LLM
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    # Step 5 - Parse result
    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    try:
        verification = json.loads(content)
        status = str(verification.get("status", "PASS")).upper()
        reason = verification.get("reason", "")
    except (json.JSONDecodeError, AttributeError):
        status = "PASS"
        reason = "Could not parse verification response; defaulting to PASS"

    # Step 6 - Store status
    updates = {
        "verification_status": [
            {"step": current_step, "status": status, "reason": reason}
        ]
    }

    # Step 7 - Handle FAIL
    if status == "FAIL":
        updates["needs_replanning"] = True
        return updates

    # Step 8 - Handle PASS
    updates["replan_attempts"] = 0
    updates["needs_replanning"] = False
    if current_step < len(plan):
        updates["current_step"] = current_step + 1
    else:
        updates["task_complete"] = True

    # Step 9 - Return state
    return updates
