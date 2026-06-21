import json
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import initialize_agent, AgentType, Tool
from travel_tools import get_destination_info, get_user_location
import os
import uvicorn
from fastapi import Body
from typing import Any, Dict
from pydantic import BaseModel, Field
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

tools = [
    Tool(
        name="get_user_location",
        func=lambda x: get_user_location(),
        description="Useful for finding the user's current location when they ask about nearby places or places near them. Input can be empty string."
    ),
    Tool(
        name="get_destination_info",
        func=get_destination_info,
        description="Useful for getting travel information about a specific destination or city. Input should be the name of the destination."
    )
]

# -------------------------------
# Step 3: Create Agent
# -------------------------------
prompt= """You are a helpful travel and trip planning assistant. 
When users ask about places to visit near them, places near their location, or visiting places in their area:
   - FIRST: Automatically call get_user_location to get the user's city/region
   - THEN: Automatically call get_destination_info with the user's city name (extracted from location) to get travel information
   - DO NOT ask follow-up questions - directly provide the information using both tools
For destination-specific queries (e.g. 'Tell me about Paris'), directly call get_destination_info with the city name.
Always return a final answer based on the tool results.
"""

agent_executor = initialize_agent(
    tools,
    model,
    agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
    verbose=True,
    return_intermediate_steps=True,
    handle_parsing_errors=True,
    agent_kwargs={"prefix": prompt}
)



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
    query: str = Field(..., min_length=1, description="The user query. Cannot be empty.")


@app.post("/ask")
async def ask(payload: AskRequest):
    """Request body: {"query": "your question"}

    Example: {"query": "Find places near me"}
    """
    if not payload.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    try:
        response = agent_executor({"input": payload.query})
        
        # Extract tools used for structured client-side handling
        tools_used = []
        for step in response.get("intermediate_steps", []):
            action = step[0]
            tools_used.append({"tool": action.tool, "tool_input": action.tool_input})
            
        return {
            "query": payload.query,
            "answer": response.get("output"),
            "tools_used": tools_used
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------
# Run Server
# -------------------------------
if __name__ == "__main__":
    
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
    