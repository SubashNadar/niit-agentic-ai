"""FastAPI application with endpoints for the support agent with checkpointing."""

import uuid
import uvicorn
from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage
from graph import build_graph
from schemas import MessageRequest, MessageResponse, ConversationStateResponse


app = FastAPI(
    title="Quick Commerce Support Agent API",
    description="API for demonstrating multi-turn conversations with checkpointing using LangGraph",
    version="0.1.0"
)


# Initialize graph (singleton pattern)
_graph = None


def get_graph():
    """Get or create the graph instance (singleton)."""
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


@app.post("/chat", response_model=MessageResponse)
async def chat(request: MessageRequest) -> MessageResponse:
    """Process a chat message through the multi-turn support agent graph."""
    try:
        graph = get_graph()
        thread_id = request.thread_id or str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}

        current_state = graph.get_state(config)

        if not current_state.values:
            # First call for this thread: no HumanMessage yet, just run the
            # greeting so the caller's opening text isn't misread as an answer.
            result = graph.invoke({"messages": []}, config)
        else:
            result = graph.invoke(
                {"messages": [HumanMessage(content=request.message)]}, config
            )

        messages = [
            {"type": message.type, "content": message.content}
            for message in result.get("messages", [])
        ]

        return MessageResponse(
            messages=messages,
            user_name=result.get("user_name"),
            issue_type=result.get("issue_type"),
            conversation_stage=result.get("conversation_stage"),
            thread_id=thread_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/conversation/{thread_id}", response_model=ConversationStateResponse)
async def get_conversation_state(thread_id: str) -> ConversationStateResponse:
    """Get the current state of a conversation by thread_id."""
    try:
        graph = get_graph()
        config = {"configurable": {"thread_id": thread_id}}
        state = graph.get_state(config)

        if not state.values:
            raise HTTPException(
                status_code=404, detail=f"Conversation '{thread_id}' not found"
            )

        return ConversationStateResponse(
            thread_id=thread_id,
            user_name=state.values.get("user_name"),
            issue_type=state.values.get("issue_type"),
            conversation_stage=state.values.get("conversation_stage"),
            message_count=len(state.values.get("messages", [])),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
