"""
Sprint 2: Building the Core of the Travel Suggestion Agent (FastAPI Edition)
--------------------------------------------------------------
Implements:
1. Baseline itinerary generator (synchronous)
2. Factual & Creative modes with user input
3. Asynchronous travel suggestion with user input

Uses:
- langchain_openai for LLM access
- FastAPI for interactive endpoints
"""

import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME")
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL")

app = FastAPI(title="Travel & Trip Planner Agent")

llm = ChatOpenAI(
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    temperature=0.3,
    max_retries=2,
)

# -----------------------------------------------------
# Task 1: Baseline Itinerary Generator
# -----------------------------------------------------


class ItineraryRequest(BaseModel):
    destination: str = Field(..., examples=["Paris"])
    theme: str = Field(..., examples=["museums and parks"])
    days: int = Field(..., gt=0, examples=[4])


class ItineraryResponse(BaseModel):
    itinerary: str


@app.post("/task1", response_model=ItineraryResponse)
def generate_itinerary(request: ItineraryRequest) -> ItineraryResponse:
    prompt = (
        f"Suggest a {request.days}-day itinerary for a family trip to "
        f"{request.destination}, focusing on {request.theme}."
    )
    try:
        result = llm.invoke(prompt)
        return ItineraryResponse(itinerary=result.content)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate itinerary: {exc}",
        ) from exc


# -----------------------------------------------------
# Task 2: Factual & Creative Modes
# -----------------------------------------------------

factual_llm = ChatOpenAI(
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    temperature=0.1,
    max_tokens=256,
    max_retries=2,
)

creative_llm = ChatOpenAI(
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    temperature=0.9,
    max_retries=2,
)


class DualModeRequest(BaseModel):
    factual_prompt: str = Field(
        ...,
        examples=["List three must-see museums in Paris with brief descriptions."],
    )
    creative_prompt: str = Field(
        ...,
        examples=["Describe a magical evening stroll through Paris for a family."],
    )


class DualModeResponse(BaseModel):
    factual: str
    creative: str


@app.post("/task2", response_model=DualModeResponse)
def generate_dual_mode_responses(request: DualModeRequest) -> DualModeResponse:
    base_prompt = (
        "You are a knowledgeable travel assistant. "
        "Answer the following travel-related question:\n\n"
    )
    try:
        factual_result = factual_llm.invoke(base_prompt + request.factual_prompt)
        creative_result = creative_llm.invoke(base_prompt + request.creative_prompt)
        return DualModeResponse(
            factual=factual_result.content,
            creative=creative_result.content,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate dual-mode responses: {exc}",
        ) from exc


# -----------------------------------------------------
# Task 3: Asynchronous Suggestion
# -----------------------------------------------------

async_llm = ChatOpenAI(
    model=GEMINI_MODEL_NAME,
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    temperature=0.5,
    max_retries=2,
)


async def generate_async_suggestion(question: str) -> str:
    prompt = (
        "You are a helpful travel assistant. "
        f"Answer the following question about travel and trip planning:\n\n{question}"
    )
    try:
        result = await async_llm.ainvoke(prompt)
        return result.content
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate async suggestion: {exc}",
        ) from exc


class AsyncSuggestionRequest(BaseModel):
    question: str = Field(
        ...,
        examples=["What are the best family-friendly activities in Tokyo?"],
    )


class AsyncSuggestionResponse(BaseModel):
    answer: str


@app.get("/task3", response_model=AsyncSuggestionResponse)
async def get_async_suggestion(
    request: AsyncSuggestionRequest = Depends(),
) -> AsyncSuggestionResponse:
    try:
        answer = await generate_async_suggestion(request.question)
        return AsyncSuggestionResponse(answer=answer)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to execute async suggestion: {exc}",
        ) from exc


# -----------------------------------------------------
# Local Script Execution
# -----------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
