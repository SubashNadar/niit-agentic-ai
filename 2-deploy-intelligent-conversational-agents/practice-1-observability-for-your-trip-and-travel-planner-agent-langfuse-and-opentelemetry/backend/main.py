# stateful_trip_agent.py
import os
from typing import Any, Optional, Tuple
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.output_parsers import StrOutputParser
from pydantic import BaseModel
import uuid
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn
from security.security import validate_token, get_user_email_from_auth0, validate_admin
from observability import flush_langfuse, shutdown_tracer
from callbacks.langfuse_callback import get_langfuse_manager
# -------------------------------
# Environment Setup 
# -------------------------------
load_dotenv(override=True)
api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL_NAME")
base_url = os.getenv("GEMINI_BASE_URL")

auth0_domain = os.getenv("AUTH0_DOMAIN")
api_audience = os.getenv("API_AUDIENCE")
role_namespace = os.getenv("AUTH0_ROLE_NAMESPACE")

if not api_key or not model_name or not base_url:
    raise ValueError("GEMINI environment variables (API_KEY, MODEL_NAME, BASE_URL) must be set in .env")

if not auth0_domain or not api_audience or not role_namespace:
    raise ValueError("Auth0 environment variables (AUTH0_DOMAIN, API_AUDIENCE, AUTH0_ROLE_NAMESPACE) must be set in .env")

# -------------------------------
# Initialize FastAPI App
# -------------------------------
app = FastAPI(title="Stateful Travel & Trip Planner Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# -------------------------------
# LLM Setup
# -------------------------------
llm = ChatOpenAI(
    model=model_name, 
    api_key=api_key, 
    base_url=base_url, 
    streaming=True,
    max_retries=3
)

# -------------------------------
# Prompt Template with Memory
# -------------------------------
try:
    manager = get_langfuse_manager()
    # Fetch prompt 'travel_itinerary', production label
    lf_prompt = manager._client.get_prompt("travel_itinerary", label="production")
    system_prompt_str = lf_prompt.prompt
    # Escape curly braces so LangChain doesn't treat them as missing input variables
    # (e.g. if the production label still points to an older version with {days}, {budget}, etc.)
    system_prompt_str = system_prompt_str.replace("{", "{{").replace("}", "}}")
except Exception as e:
    print(f"Warning: Failed to fetch prompt 'travel_itinerary' from Langfuse: {e}")
    system_prompt_str = "You are a helpful travel assistant. Remember the user's trip details, activities, and preferences during this session."

prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt_str),
    MessagesPlaceholder(variable_name="chat_history"),
    ("user", "{input}")
])

# -------------------------------
# Session Memory Store
# -------------------------------
store = {}

def get_session_history(session_id: str) -> InMemoryChatMessageHistory:
    if session_id not in store:
        store[session_id] = InMemoryChatMessageHistory()
    return store[session_id]

# -------------------------------
# Core LCEL Chain
# -------------------------------
core_chain = prompt | llm | StrOutputParser()

# -------------------------------
# Wrap with Session-Based Memory
# -------------------------------
stateful_chain = RunnableWithMessageHistory(
    runnable=core_chain,
    get_session_history=get_session_history,
    input_messages_key="input",
    history_messages_key="chat_history"
)

# -------------------------------
# FastAPI Endpoint
# -------------------------------

class ChatInput(BaseModel):
    input: str
    session_id: str

## Task 2 : Setup Langfuse callback handler and configure chain execution config
def setup_langfuse_callback(session_id: str, token_payload: dict) -> Tuple[dict, Optional[Any]]:
    """
    Setup Langfuse callback handler and configure chain execution config.

    Args:
        session_id: Session ID for trace grouping
        token_payload: Decoded JWT token payload

    Returns:
        Tuple of (config dict, callback_handler) where config is ready for chain execution
    """
    user_id = token_payload.get("sub", "unknown")
    user_email = token_payload.get("email")

    raw_token = token_payload.get("_raw_token")
    if not user_email and raw_token:
        user_email = get_user_email_from_auth0(raw_token)

    manager = get_langfuse_manager()
    handler = manager.get_handler()
    trace_name = "travel-planner-chat"

    config = {
        "configurable": {"session_id": session_id},
        "callbacks": [handler],
        "metadata": {
            "langfuse_session_id": session_id,
            "langfuse_user_id": user_email or user_id,
            "langfuse_trace_name": trace_name,
            "langfuse_tags": ["travel-planner", "chat"],
            "session_id": session_id,
            "user_email": user_email,
            "user_id": user_id,
        },
        "run_name": trace_name,
        "tags": ["travel-planner", "chat"],
    }

    return config, handler


## Task 2:  Flush Langfuse traces.
async def flush_langfuse_traces(callback_handler) -> None:
    """Flush Langfuse traces after a streamed response completes."""
    flush_langfuse()
    get_langfuse_manager().flush()

@app.get("/new-session")
def new_session():
    """Generate a new chat session ID."""
    return {"session_id": str(uuid.uuid4())}

@app.get("/admin")
def admin_only_endpoint(token_payload: dict = Depends(validate_admin)):
    """An endpoint only accessible by admins."""
    return {"message": "Welcome, Admin!", "user_data": token_payload}

@app.post("/chat")
async def chat(payload: ChatInput, token_payload: dict = Depends(validate_token)):
    """
    Stateful chat endpoint that remembers context per session.
    Streams the model's response token by token.
    """
       
    # Setup Langfuse callback handler and execution config (same pattern as demo-2)
    config, callback_handler = setup_langfuse_callback(payload.session_id, token_payload)

    async def event_generator():
        try:
            # Use .astream() for non-blocking streaming in an async context
            async for chunk in stateful_chain.astream({"input": payload.input}, config=config):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            # Log the full error for debugging
            print(f"Error during stream: {e}")
            yield f"data: Error: {str(e)}\n\n"
        finally:
            # Ensure traces are flushed at end of stream
            await flush_langfuse_traces(callback_handler)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.on_event("shutdown")
async def shutdown_event():
    """Flush Langfuse traces and OpenTelemetry spans on application shutdown."""
    flush_langfuse()
    shutdown_tracer()

# -------------------------------
# Run App
# -------------------------------
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
