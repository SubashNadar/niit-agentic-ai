from fastapi import FastAPI, Query
from langchain_core.messages import HumanMessage
from graph.graph import app_graph
import asyncio
import uvicorn

app = FastAPI(
    title="Market Research Agent",
    description="Plan-Act-Check agent for market research with web search and analysis",
    version="0.1.0"
)


@app.post("/research")
async def research(
    query: str = Query(..., description="Market research query")
):
    """Run the graph-driven research workflow for a provided query."""
    # Step 1 - Validate query
    if not query.strip():
        return {"status": "error", "message": "Query cannot be empty"}

    # Step 2 - Initialize state
    state = {
        "messages": [HumanMessage(content=query)],
        "plan": [],
        "current_step": 1,
        "execution_results": [],
        "verification_status": [],
        "task_complete": False,
        "needs_replanning": False,
        "replan_attempts": 0,
    }

    # Step 3 - Invoke graph (in a thread so the blocking call doesn't stall the event loop)
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(app_graph.invoke, state, {"recursion_limit": 25}),
            timeout=60,
        )
    # Step 4 - Handle timeout
    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "message": "Request timed out after 60 seconds. Try a simpler or more specific query.",
        }
    # Step 5 - Handle exception
    except Exception as e:
        return {"status": "error", "message": f"Execution error: {str(e)}"}

    # Step 6 - Return success
    return {
        "status": "success",
        "task_complete": result.get("task_complete", False),
        "plan": result["plan"],
        "execution_results": result["execution_results"],
        "verification_status": result["verification_status"],
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
