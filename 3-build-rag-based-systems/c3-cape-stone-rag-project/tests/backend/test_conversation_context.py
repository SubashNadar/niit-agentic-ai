from app.schemas.query import ConversationMessage, QueryRequest
from app.services.streaming.stream_query import build_contextual_query


def test_query_request_accepts_conversation_history() -> None:
    payload = QueryRequest(
        query="What about memory?",
        conversation=[
            ConversationMessage(role="user", content="Which method has lowest latency?"),
            ConversationMessage(role="assistant", content="Linear Attention."),
        ],
    )

    assert payload.conversation[0].role == "user"


def test_build_contextual_query_keeps_current_question_last() -> None:
    contextual = build_contextual_query(
        "What about memory?",
        [
            ConversationMessage(role="user", content="Which method has lowest latency?"),
            ConversationMessage(role="assistant", content="Linear Attention."),
        ],
    )

    assert "Conversation so far:" in contextual
    assert "user: Which method has lowest latency?" in contextual
    assert contextual.endswith("Current question: What about memory?")
