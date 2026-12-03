import os
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

# -------------------------------
# Environment setup
# -------------------------------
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
# Step 1: Sentiment Classification Prompt
# -------------------------------
sentiment_prompt = ChatPromptTemplate.from_messages([
    ("system", "Classify the sentiment of the following feedback as POSITIVE, NEGATIVE, or NEUTRAL. Respond with only one word."),
    ("user", "{feedback}")
])
sentiment_chain = sentiment_prompt | llm | StrOutputParser()

# -------------------------------
# Step 2: Urgency Classification Function
# -------------------------------
def assign_urgency(inputs: dict) -> dict:
    sentiment = inputs.get("sentiment", "").strip().upper()
    feedback = inputs.get("feedback", "")
    if "NEGATIVE" in sentiment:
        urgency = "HIGH"
    elif "NEUTRAL" in sentiment:
        urgency = "MEDIUM"
    else:
        urgency = "LOW"
    return {"feedback": feedback, "sentiment": sentiment, "urgency": urgency}

urgency_step = RunnableLambda(assign_urgency)

# -------------------------------
# Step 3: Response Strategy Prompt
# -------------------------------
strategy_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a customer service expert for a travel agency. Generate a professional response strategy based on the feedback. The sentiment is {sentiment} and the urgency level is {urgency}."),
    ("user", "{feedback}")
])
strategy_chain = strategy_prompt | llm | StrOutputParser()

# -------------------------------
# Step 4: Full LCEL Chain
# -------------------------------
full_chain = (
    {"feedback": RunnablePassthrough(), "sentiment": sentiment_chain}
    | urgency_step
    | {
        "feedback": lambda x: x["feedback"],
        "sentiment": lambda x: x["sentiment"],
        "urgency": lambda x: x["urgency"],
        "strategy": strategy_chain
    }
)

# -------------------------------
# Step 5: FastAPI Setup
# -------------------------------
app = FastAPI(title="Travel Feedback Analyzer - LCEL")

class FeedbackInput(BaseModel):
    feedback: str

class FeedbackResponse(BaseModel):
    feedback: str
    sentiment: str
    urgency: str
    strategy: str

@app.post("/analyze_feedback", response_model=FeedbackResponse)
async def analyze_feedback(input_data: FeedbackInput):
    result = full_chain.invoke(input_data.feedback)
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("feedback_chain:app", host="0.0.0.0", port=8000)
