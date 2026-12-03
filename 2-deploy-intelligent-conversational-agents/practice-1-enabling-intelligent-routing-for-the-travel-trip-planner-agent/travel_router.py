import os
from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnableBranch

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL_NAME", "gemini-2.0-flash")
base_url = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")

if not api_key:
    raise ValueError("GEMINI_API_KEY is not set. Please configure it in your .env file.")

# Initialize LLM
llm = ChatOpenAI(
    model=model_name,
    api_key=api_key,
    base_url=base_url
)

# -------------------------------
# Step 1: Intent Classification
# -------------------------------
intent_prompt = ChatPromptTemplate.from_messages([
    ("system", "Classify this travel-related query as one of the following:\n"
               "- BOOKING: user wants to book/reserve a trip, hotel, or flight.\n"
               "- CANCELLATION: user wants to cancel or change an existing booking.\n"
               "- GENERAL: user is asking about travel info or suggestions.\n"
               "Respond with only one word: BOOKING, CANCELLATION, or GENERAL."),
    ("user", "{query}")
])
intent_chain = intent_prompt | llm | StrOutputParser()

# -------------------------------
# Step 2: Condition Functions
# -------------------------------
def is_booking(inputs: dict) -> bool:
    return "BOOKING" in inputs.get("intent", "").upper()

def is_cancellation(inputs: dict) -> bool:
    return "CANCELLATION" in inputs.get("intent", "").upper()

# -------------------------------
# Step 3: Branch Chains
# -------------------------------
booking_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a booking assistant. Handle the following booking request."),
    ("user", "{query}")
])
booking_chain = booking_prompt | llm | StrOutputParser()

cancellation_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a cancellation assistant. Handle the following cancellation request."),
    ("user", "{query}")
])
cancellation_chain = cancellation_prompt | llm | StrOutputParser()

general_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a travel guide. Handle the following general inquiry."),
    ("user", "{query}")
])
general_chain = general_prompt | llm | StrOutputParser()

# -------------------------------
# Step 4: Router
# -------------------------------
router = RunnableBranch(
    (is_booking, booking_chain),
    (is_cancellation, cancellation_chain),
    general_chain
)

# -------------------------------
# Step 5: Orchestration
# -------------------------------
def log_intent(inputs: dict) -> dict:
    intent = inputs.get("intent", "").strip()
    logger.info(f"Evaluated Intent: {intent}")
    return inputs

full_chain = (
    {"query": lambda x: x, "intent": {"query": lambda x: x} | intent_chain}
    | RunnableLambda(log_intent)
    | router
)

# -------------------------------
# Step 6: FastAPI Setup
# -------------------------------
app = FastAPI(title="Travel Query Router")

class QueryInput(BaseModel):
    query: str

class QueryResponse(BaseModel):
    query: str
    response: str

@app.post("/route_query", response_model=QueryResponse)
async def route_query(input_data: QueryInput):
    result = full_chain.invoke(input_data.query)
    return QueryResponse(query=input_data.query, response=result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("travel_router:app", host="0.0.0.0", port=8000)
