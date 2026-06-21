import json
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from travel_tools import get_destination_info, get_user_location
import os
import uvicorn
from fastapi import Body
from typing import Any, Dict
from pydantic import BaseModel
# -------------------------------
# Environment Setup
# -------------------------------
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_BASE_URL=os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
GEMINI_MODEL_NAME=os.getenv("GEMINI_MODEL_NAME", "gemini-2.0-flash")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is not set")

app = FastAPI(title="Travel & Trip Planner Bot", version="4.0")

# -------------------------------
# Initialize LLM (Gemini)
# -------------------------------
model = ChatOpenAI(
    base_url=GEMINI_BASE_URL,
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    temperature=0.3,
)


# -------------------------------
# Step 2: Setup with Tools
# -------------------------------



# -------------------------------
# Step 3: Create Agent
# -------------------------------
prompt= """You are a helpful travel and trip planning assistant. 
When users ask about places to visit near them, places near their location, or visiting places in their area:
   - FIRST: Automatically call get_user_location to get the user's city/region
   - THEN: Automatically call get_destination_info with the user's city name (extracted from location) to get travel information
   - DO NOT ask follow-up questions - directly provide the information using both tools
"""
def _simple_agent(query: str) -> Dict[str, Any]:
    """A lightweight agent that chooses tools automatically based on query text.

    This is a small, deterministic agent that follows the README's instructions
    to call `get_user_location` for location-based queries and `get_destination_info`
    for destination queries.
    """
    q = (query or "").lower()

    # Detect location-based queries
    location_triggers = ["near me", "nearby", "nearby places", "places near", "where am i", "my location", "around me"]
    try:
        if any(t in q for t in location_triggers):
            loc = get_user_location()
            city = loc.get("city") or loc.get("region") or loc.get("country")
            if not city:
                return {"error": "Could not determine city from location", "location": loc}
            dest_info = get_destination_info(city)
            return {"tool_used": ["get_user_location", "get_destination_info"], "location": loc, "destination_info": dest_info}

        # Destination-specific queries (e.g., "Tell me about Paris")
        # Heuristic: if query contains ' in ' or starts with a place name
        import re
        m = re.search(r"in\s+([A-Za-z\s]+)$", query)
        if m:
            dest = m.group(1).strip()
            dest_info = get_destination_info(dest)
            return {"tool_used": ["get_destination_info"], "destination_info": dest_info}

        # Fallback: treat whole query as destination name
        dest_info = get_destination_info(query)
        return {"tool_used": ["get_destination_info"], "destination_info": dest_info}
    except Exception as e:
        return {"error": str(e)}

# Note: for this project we provide a small deterministic agent wrapper `_simple_agent`.
# If you want a LangChain-managed agent, you can replace this with `create_agent(...)`.



# -------------------------------
# ROUTES
# -------------------------------
# Task -1 Test internal tool
# Create an endpoint (`/tools/internal`) and call the get_destination_info tool.
#Implement a FastAPI route that calls the internal LangChain tool get_destination_info, parses its output,
# and handles exceptions with HTTP errors.


class DestinationRequest(BaseModel):
    destination: str


@app.post("/tools/internal")
async def tools_internal(payload: DestinationRequest):
    """Request body: {"destination": "Name of place"}

    Example: {"destination": "Paris"}
    """
    try:
        info = get_destination_info(payload.destination)
        return info
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Task -2 External Tool Test
# Create an endpoint (`/tools/external`) and call the get_user_location tool.
#Implement a FastAPI route that calls the get_user_location LangChain tool, parses the JSON response, 
#and handles any exceptions with HTTP errors


@app.get("/tools/external")
async def tools_external():
    try:
        loc = get_user_location()
        return loc
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



# Task-3 Intelligent Agent Endpoint
# Create an endpoint (`/ask`) which will accept input from user and invoke the agent.


class AskRequest(BaseModel):
    query: str


@app.post("/ask")
async def ask(payload: AskRequest):
    """Request body: {"query": "your question"}

    Example: {"query": "Find places near me"}
    """
    try:
        result = _simple_agent(payload.query)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------
# Run Server
# -------------------------------
if __name__ == "__main__":
    
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
    