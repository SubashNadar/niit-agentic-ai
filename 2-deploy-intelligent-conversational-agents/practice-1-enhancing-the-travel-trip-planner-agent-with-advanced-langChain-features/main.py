"""
Sprint 3 Solution — Travel & Trip Planner Agent
LangChain + FastAPI + ChatOpenAI (via langchain_openai)

Implements:
  • Task 1: Fetch Prompt from Langfuse
  • Task 2: Few-Shot Prompting with ChatPromptTemplate.from_messages()
  • Task 3: Structured Output with PydanticOutputParser
"""

import os
from typing import List
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

# LangChain imports
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.exceptions import OutputParserException
from langfuse import Langfuse

# -------------------------------------------------------------------
# Load environment
# -------------------------------------------------------------------
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-3.5-flash")
if not GEMINI_API_KEY:
    raise RuntimeError("Please set GEMINI_API_KEY in your .env file.")

# -------------------------------------------------------------------
# Initialize FastAPI app
# -------------------------------------------------------------------
app = FastAPI(
    title="Travel Planner Advanced - Sprint 3",
    description="Enhancing the Travel Trip Planner Agent with Advanced LangChain Features"
)

# -------------------------------------------------------------------
# Initialize the Langfuse client
# -------------------------------------------------------------------
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

langfuse_client = None
if LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY and not LANGFUSE_PUBLIC_KEY.startswith("pk-lf-placeholder"):
    try:
        langfuse_client = Langfuse(
            public_key=LANGFUSE_PUBLIC_KEY,
            secret_key=LANGFUSE_SECRET_KEY,
            host=LANGFUSE_HOST
        )
    except Exception as e:
        print(f"Warning: Failed to initialize Langfuse client: {e}")
else:
    print("Warning: Langfuse credentials missing or placeholder. Task 1 endpoints will fail if called.")

# -------------------------------------------------------------------
# Helper: initialize LLM client
# -------------------------------------------------------------------
llm = ChatOpenAI(
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    temperature=0.3,
    max_retries=2,
)

# -------------------------------------------------------------------
# Task 1 — Fetch Prompt from Langfuse
# -------------------------------------------------------------------
class ItineraryRequest(BaseModel):
    destination: str = Field(..., min_length=1, description="Travel destination")
    days: int = Field(..., ge=1, le=30, description="Number of days for the trip")
    budget: str = Field(..., min_length=1, description="Budget for the trip (e.g. $1000, low, medium, high)")

@app.get("/task1")
async def get_itinerary(
    destination: str = Query(..., min_length=1, description="Travel destination"),
    days: int = Query(..., ge=1, le=30, description="Number of days for the trip"),
    budget: str = Query(..., min_length=1, description="Budget for the trip")
):
    """
    Retrieves a production prompt from Langfuse, compiles it with user query parameters,
    invokes the LLM, and returns the response.
    """
    if not langfuse_client:
        raise HTTPException(
            status_code=500,
            detail="Langfuse client is not initialized. Please configure LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY."
        )

    # Validate parameters using Pydantic
    try:
        req = ItineraryRequest(destination=destination, days=days, budget=budget)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=f"Validation error: {e.errors()}")

    try:
        # Fetch prompt 'travel_itinerary', production label
        prompt = langfuse_client.get_prompt("travel_itinerary", label="production")
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail=f"Prompt 'travel_itinerary' (production) not found on Langfuse: {str(e)}"
        )

    try:
        # Compile prompt with user inputs supporting both single and double braces
        template_str = prompt.prompt
        compiled_prompt_str = template_str
        for key, val in [("destination", req.destination), ("days", str(req.days)), ("budget", req.budget)]:
            compiled_prompt_str = compiled_prompt_str.replace(f"{{{key}}}", val)
            compiled_prompt_str = compiled_prompt_str.replace(f"{{{{{key}}}}}", val)
        
        # Invoke the LLM
        response = llm.invoke(compiled_prompt_str)
        return {"response": response.content}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating itinerary: {str(e)}"
        )

# -------------------------------------------------------------------
# Task 2 — Few-Shot Prompting with ChatPromptTemplate.from_messages()
# -------------------------------------------------------------------
class UserQuery(BaseModel):
    query: str = Field(..., min_length=1, description="User's travel preference query")

# Define few-shot examples and system message
system_message = (
    "You are a helpful travel planning assistant. Provide personalized recommendations based on the user's travel preferences. "
    "Structure your recommendations clearly, with a brief day-by-day highlight and key practical tips tailored to the group type (solo, couple, family)."
)

# Example 1: Solo Traveler
example_1_human = "I am a solo traveler going to Tokyo for 3 days on a medium budget."
example_1_ai = (
    "Destination: Tokyo, Japan (3 Days) - Solo Traveler\n\n"
    "Day 1: Explore modern Tokyo. Visit Shibuya Crossing and Harajuku. Dinner at a tiny ramen shop in Omoide Yokocho.\n"
    "Day 2: Historic Tokyo. Visit Senso-ji Temple in Asakusa. Walk around Ueno Park and visit the Tokyo National Museum.\n"
    "Day 3: Pop culture & views. Visit Akihabara for electronics/anime. Go to the Tokyo Metropolitan Government Building for free panoramic views.\n\n"
    "Solo Tips:\n"
    "- Stay in a social hostel or capsule hotel in Shinjuku to meet people.\n"
    "- Use public transit (Suica/Pasmo card) for easy navigating.\n"
    "- Don't hesitate to eat alone; counter seating is very common in Tokyo."
)

# Example 2: Couple
example_2_human = "We are a couple planning a romantic 4-day trip to Paris on a high budget."
example_2_ai = (
    "Destination: Paris, France (4 Days) - Couple\n\n"
    "Day 1: Arrival & Romance. Walk along the Seine, visit Eiffel Tower at night. Fine dining at a Michelin-starred restaurant.\n"
    "Day 2: Art & Coffee. Visit the Louvre early, walk through the Tuileries Garden, and enjoy coffee and pastries in Saint-Germain-des-Prés.\n"
    "Day 3: Palace of Versailles. Take a day trip to Versailles, tour the gardens, and rent a rowboat on the Grand Canal.\n"
    "Day 4: Montmartre Sunset. Explore the bohemian streets of Montmartre, visit Sacré-Cœur, and have a cozy portrait sketched.\n\n"
    "Couple Tips:\n"
    "- Book a boutique hotel in Le Marais for a charming atmosphere.\n"
    "- Reserve top restaurants weeks in advance to secure intimate seating.\n"
    "- Consider a private evening cruise on the Seine for a special experience."
)

# Example 3: Family
example_3_human = "We are a family of 4 with kids visiting Orlando for 5 days on a budget."
example_3_ai = (
    "Destination: Orlando, USA (5 Days) - Family (4 pax)\n\n"
    "Day 1: Theme park magic. Spend the day at Magic Kingdom, focusing on classic rides. Watch fireworks.\n"
    "Day 2: Science and discovery. Visit the Orlando Science Center (interactive for kids). Pool time at the resort.\n"
    "Day 3: Nature and animals. Visit Gatorland or take an airboat ride to see real Florida wildlife.\n"
    "Day 4: Universal Studios. Visit Islands of Adventure, especially the Harry Potter areas.\n"
    "Day 5: Relaxed day. Walk around Lake Eola, paddle in a swan boat, and shop at the premium outlets.\n\n"
    "Family Tips:\n"
    "- Rent a vacation home or suite with a kitchen to save on food costs.\n"
    "- Bring a stroller and pack snacks/water bottles for the parks.\n"
    "- Plan rest afternoons to keep kids from getting overtired."
)

# Combine into a single chat template using from_messages
few_shot_prompt_template = ChatPromptTemplate.from_messages([
    ("system", system_message),
    ("human", example_1_human),
    ("ai", example_1_ai),
    ("human", example_2_human),
    ("ai", example_2_ai),
    ("human", example_3_human),
    ("ai", example_3_ai),
    ("human", "{query}")
])

@app.post("/task2")
async def task2(payload: UserQuery):
    """
    Creates a few-shot prompting structure to generate a personalized, day-by-day travel itinerary.
    """
    try:
        # Construct the few-shot prompt
        formatted_messages = few_shot_prompt_template.format_messages(query=payload.query)
        # Invoke the LLM
        response = llm.invoke(formatted_messages)
        return {"response": response.content}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating personalized itinerary: {str(e)}"
        )

# -------------------------------------------------------------------
# Task 3 — Structured Output Parsing (PydanticOutputParser)
# -------------------------------------------------------------------
# Define Pydantic schema for validated output
class TripPlan(BaseModel):
    destination: str = Field( 
        ...,
        min_length=1,
        description="Travel destination"
    )
    days: int = Field( 
        ...,
        ge=1,
        le=30,
        description="Number of days for the trip"
    )
    estimated_cost: str = Field( 
        ...,
        min_length=1,
        description="Estimated total cost for the trip"
    )
    highlights: List[str] = Field( 
        ...,
        min_items=1,
        max_items=10,
        description="Top highlights of the destination"
    )

class TripPlanRequest(BaseModel):
    destination: str = Field(..., min_length=1)
    days: int = Field(..., ge=1, le=30)
    budget: int = Field(..., ge=0)

# Set up the PydanticOutputParser
trip_plan_parser = PydanticOutputParser(pydantic_object=TripPlan)

# Prompt template for structured output parsing
structured_prompt_template = ChatPromptTemplate.from_messages([
    ("system", "You are an expert travel agent. Provide a summary of the trip according to the format instructions below.\n\n{format_instructions}"),
    ("human", "Destination: {destination}\nDays: {days}\nBudget: {budget}")
])

@app.post("/task3", response_model=TripPlan)
async def task3(payload: TripPlanRequest):
    """
    Retrieves user input, formats the prompt with PydanticOutputParser's instructions,
    invokes the LLM, and parses the response into the TripPlan model schema.
    """
    try:
        # Get formatting instructions
        format_instructions = trip_plan_parser.get_format_instructions()
        
        # Format the prompt messages
        formatted_messages = structured_prompt_template.format_messages(
            destination=payload.destination,
            days=payload.days,
            budget=payload.budget,
            format_instructions=format_instructions
        )
        
        # Invoke the LLM
        response = llm.invoke(formatted_messages)
        
        # Parse the structured JSON response
        parsed_plan = trip_plan_parser.parse(response.content)
        return parsed_plan
        
    except OutputParserException as e:
        raise HTTPException(
            status_code=422,
            detail=f"Failed to parse LLM response into structured TripPlan model: {str(e)}"
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=422,
            detail=f"Validation error on parsed response: {e.errors()}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

# -------------------------------------------------------------------
# Entry point
# -------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    # Correct entry point is main:app since this file is main.py
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
