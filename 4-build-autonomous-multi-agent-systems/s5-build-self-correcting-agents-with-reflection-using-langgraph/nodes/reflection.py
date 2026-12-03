import json
from langchain_core.messages import SystemMessage, HumanMessage
from state import DocumentationReflectionState
from llm import llm
from nodes.generation import clean_markdown_fences


def parse_json_response(content: str) -> dict:
    """Parse JSON from an LLM response, removing ```json / ``` fences if present."""
    content = content.strip()
    if content.startswith("```json"):
        content = content[len("```json"):]
    elif content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    return json.loads(content.strip())


def reflection_node(state: DocumentationReflectionState):
    """Critique generated documentation and refine it when below the quality threshold."""
    task_description = state["task_description"]
    draft_output = state["draft_output"]
    iteration_count = state.get("iteration_count", 0)
    quality_threshold = state.get("quality_threshold", 8.0)
    max_iterations = state.get("max_iterations", 3)

    system_prompt = (
        "You are an expert technical documentation reviewer. You critically and "
        "honestly evaluate README documentation for Python code, and when it falls "
        "short you rewrite it to fix every issue you found. You always respond with "
        "valid JSON only."
    )

    human_prompt = f"""Evaluate the following README documentation for the given Python code.

Score each criterion from 0 to 10:
1. **Completeness** - Are Overview, Installation, Usage, and API Documentation present? Are all public functions/classes documented with parameters, return values, and exceptions?
2. **Clarity** - Is it well-organized, beginner-friendly, and free of ambiguity?
3. **Examples** - Are there practical, correct, runnable code examples covering common use cases and edge cases?

The overall_score is the average of the three scores.
The quality threshold is {quality_threshold}.
If overall_score < {quality_threshold}, you MUST also provide "refined_content": a fully rewritten README.md (Markdown) that addresses every issue and suggestion. Otherwise set "refined_content" to an empty string.

Respond ONLY with JSON in exactly this format:
{{
  "scores": {{"completeness": <0-10>, "clarity": <0-10>, "examples": <0-10>}},
  "issues": ["<issue 1>", "..."],
  "suggestions": ["<suggestion 1>", "..."],
  "overall_score": <0-10>,
  "summary": "<brief summary of the critique>",
  "refined_content": "<improved README markdown or empty string>"
}}

Python code:
```python
{task_description}
```

Current documentation:
{draft_output}"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    updates = {"messages": [response]}

    try:
        critique = parse_json_response(response.content)
        overall_score = float(critique.get("overall_score", 5.0))
        scores = critique.get("scores", {})
        issues = critique.get("issues", [])
        summary = critique.get("summary", "")
        refined_content = critique.get("refined_content", "") or ""

        feedback = (
            f"Iteration {iteration_count + 1}: score {overall_score:.1f}/10 "
            f"(completeness={scores.get('completeness', 'n/a')}, "
            f"clarity={scores.get('clarity', 'n/a')}, "
            f"examples={scores.get('examples', 'n/a')}). {summary}"
        )
        if issues:
            feedback += " Issues: " + "; ".join(issues)
    except (json.JSONDecodeError, TypeError, ValueError):
        overall_score = 5.0
        refined_content = ""
        feedback = (
            f"Iteration {iteration_count + 1}: could not parse critique JSON; "
            f"using fallback score {overall_score:.1f}/10."
        )

    updates["quality_score"] = overall_score
    updates["reflection_feedback"] = [feedback]

    if overall_score < quality_threshold and iteration_count < max_iterations:
        if refined_content.strip():
            updates["draft_output"] = clean_markdown_fences(refined_content)
        updates["iteration_count"] = iteration_count + 1
        updates["output_approved"] = False
    else:
        updates["output_approved"] = True

    return updates
