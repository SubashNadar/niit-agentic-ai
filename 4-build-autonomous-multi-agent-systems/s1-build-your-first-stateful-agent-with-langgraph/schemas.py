"""State and API request/response schemas for the support agent with checkpointing."""

from typing import TypedDict, Annotated, List, Optional
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class SupportAgentState(TypedDict):
    """State schema for the support agent conversation."""

    messages: Annotated[list, add_messages]
    user_name: str
    issue_type: str
    conversation_stage: str


class MessageRequest(BaseModel):
    """Request model for sending a message to the graph."""

    message: str
    thread_id: Optional[str] = None


class MessageResponse(BaseModel):
    """Response model containing the graph execution result."""

    messages: List[dict]
    user_name: Optional[str] = None
    issue_type: Optional[str] = None
    conversation_stage: Optional[str] = None
    thread_id: str


class ConversationStateResponse(BaseModel):
    """Response model for retrieving conversation state."""

    thread_id: str
    user_name: Optional[str] = None
    issue_type: Optional[str] = None
    conversation_stage: Optional[str] = None
    message_count: int
