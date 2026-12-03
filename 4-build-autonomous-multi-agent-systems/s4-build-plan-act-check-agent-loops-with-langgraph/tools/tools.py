from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool

# DuckDuckGo search with a timeout so a slow request can't hang the agent
ddg_search = DuckDuckGoSearchRun(timeout=10)


@tool
def search_web(query: str) -> str:
    """Search the web for current information using DuckDuckGo."""
    try:
        result = ddg_search.invoke(query)
    except Exception as e:
        return f"Search error: {e}"

    if not result or not str(result).strip():
        return "No results found. Try a different search query."

    return result


@tool
def calculate(expression: str) -> str:
    """Evaluate mathematical expressions."""
    try:
        # No builtins available, so only plain arithmetic can be evaluated
        result = eval(expression, {"__builtins__": {}}, {})
        return f"Result: {round(result, 2)}"
    except Exception as e:
        return f"Calculation error: {e}"
