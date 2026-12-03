from langchain_core.messages import HumanMessage, SystemMessage
from state import DocumentationReflectionState
from llm import llm


def clean_markdown_fences(content: str) -> str:
    """Strip a wrapping ```markdown / ```md / ``` code fence if the LLM added one."""
    content = content.strip()
    if content.startswith("```markdown"):
        content = content[len("```markdown"):]
    elif content.startswith("```md"):
        content = content[len("```md"):]
    elif content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    return content.strip()


def generation_node(state: DocumentationReflectionState):
    """Generate initial technical documentation."""
    task_description = state["task_description"]

    system_prompt = (
        "You are an expert technical writer who creates clear, comprehensive "
        "documentation for Python code. Write in beginner-friendly language, "
        "explain technical terms when first used, and always output valid Markdown."
    )

    human_prompt = f"""Generate a complete README.md for the following Python code.

The README must include these sections:
1. **Overview** - what the code does and why it is useful
2. **Installation** - requirements and setup steps
3. **Usage** - practical, runnable usage examples with code blocks
4. **API Documentation** - every public function/class with parameters, types, return values, and raised exceptions

Guidelines:
- Use beginner-friendly language
- Include at least one complete, working example
- Mention edge cases and error handling where relevant
- Output ONLY the Markdown content of the README (do not wrap it in a code fence)

Python code:
```python
{task_description}
```"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    documentation = clean_markdown_fences(response.content)

    # Return only the updated fields; LangGraph merges them into the state.
    return {
        "draft_output": documentation,
        "iteration_count": 0,
        "output_approved": False,
        "messages": [response],
    }
