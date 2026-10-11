"""Streaming chat API tests: the SSE contract, credits on confirm, and per-user access."""

from __future__ import annotations

import json

from tests.test_intake import ANSWERS


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for frame in text.split("\n\n"):
        name, data = None, None
        for line in frame.splitlines():
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        if name is not None:
            events.append((name, data or {}))
    return events


def send(client, headers, conversation_id: str, content: str) -> list[tuple[str, dict]]:
    response = client.post(
        f"/chat/conversations/{conversation_id}/messages", json={"content": content}, headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def new_conversation(client, headers) -> str:
    response = client.post("/chat/conversations", headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def test_new_conversation_opens_with_a_greeting_and_first_question(client, auth_headers):
    body = client.post("/chat/conversations", headers=auth_headers).json()

    assert body["status"] == "collecting"
    assert body["messages"][0]["role"] == "assistant"
    assert "kind of event" in body["messages"][0]["content"]
    assert body["missing"][0] == "Event"
    assert body["collected"] == []


def test_streamed_turns_complete_the_brief_then_confirm_creates_a_plan(client, auth_headers):
    cid = new_conversation(client, auth_headers)

    for answer in ANSWERS[:-1]:
        events = send(client, auth_headers, cid, answer)
        assert events[-1][0] == "done"
        assert any(name == "token" for name, _ in events)
        assert any(name == "state" for name, _ in events)

    final = send(client, auth_headers, cid, ANSWERS[-1])
    names = [name for name, _ in final]
    assert "ready" in names
    state_event = next(data for name, data in final if name == "state")
    assert state_event["status"] == "ready"
    assert state_event["missing"] == []

    confirmed = send(client, auth_headers, cid, "yes")
    plan_event = next(data for name, data in confirmed if name == "plan_created")
    assert confirmed[-1] == ("done", {"conversation_id": cid, "status": "planned"})

    assert client.get("/me", headers=auth_headers).json()["credits"] == 0
    plan = client.get(f"/plans/{plan_event['plan_id']}", headers=auth_headers).json()
    assert plan["blueprint"]["brief"]["city"] == "Bengaluru"
    assert plan["blueprint"]["brief"]["services"] == ["photography", "food"]


def test_streamed_tokens_rebuild_the_saved_reply(client, auth_headers):
    cid = new_conversation(client, auth_headers)

    events = send(client, auth_headers, cid, "AI workshop")
    streamed = "".join(data["text"] for name, data in events if name == "token")

    transcript = client.get(f"/chat/conversations/{cid}", headers=auth_headers).json()["messages"]
    assert transcript[-1] == {"role": "assistant", "content": streamed}
    assert transcript[-2] == {"role": "user", "content": "AI workshop"}


def test_confirm_without_credits_explains_and_keeps_the_brief(client, auth_headers):
    # First conversation spends the only free credit.
    first = new_conversation(client, auth_headers)
    for answer in ANSWERS:
        send(client, auth_headers, first, answer)
    send(client, auth_headers, first, "yes")
    assert client.get("/me", headers=auth_headers).json()["credits"] == 0

    second = new_conversation(client, auth_headers)
    for answer in ANSWERS:
        send(client, auth_headers, second, answer)
    events = send(client, auth_headers, second, "yes")

    assert not any(name == "plan_created" for name, _ in events)
    record = client.get(f"/chat/conversations/{second}", headers=auth_headers).json()
    assert record["status"] == "ready"
    assert "out of credits" in record["messages"][-1]["content"]


def test_planned_conversation_refuses_more_messages(client, auth_headers):
    cid = new_conversation(client, auth_headers)
    for answer in ANSWERS:
        send(client, auth_headers, cid, answer)
    send(client, auth_headers, cid, "yes")

    response = client.post(f"/chat/conversations/{cid}/messages", json={"content": "hello"}, headers=auth_headers)
    assert response.status_code == 409


def test_chat_requires_login(client):
    assert client.post("/chat/conversations").status_code == 401


def test_conversations_are_private_to_their_owner(client, auth_headers):
    cid = new_conversation(client, auth_headers)
    other = client.post("/auth/signup", json={"email": "nosy@example.com", "password": "correct-horse-1"}).json()
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    assert client.get(f"/chat/conversations/{cid}", headers=other_headers).status_code == 404
    assert client.post(f"/chat/conversations/{cid}/messages", json={"content": "hi"}, headers=other_headers).status_code == 404


def test_conversation_list_is_per_user_and_titled_by_event(client, auth_headers):
    cid = new_conversation(client, auth_headers)
    send(client, auth_headers, cid, "AI workshop")

    listing = client.get("/chat/conversations", headers=auth_headers).json()
    assert [item["id"] for item in listing] == [cid]
    assert listing[0]["title"] == "AI workshop"
    assert listing[0]["status"] == "collecting"

    other = client.post("/auth/signup", json={"email": "list@example.com", "password": "correct-horse-1"}).json()
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get("/chat/conversations", headers=other_headers).json() == []


def test_free_text_first_message_fills_what_it_says(client, auth_headers):
    cid = new_conversation(client, auth_headers)
    events = send(client, auth_headers, cid, "A one-day AI workshop for 150 people in Pune")
    state_event = next(data for name, data in events if name == "state")

    collected = {item["key"]: item["value"] for item in state_event["collected"]}
    assert collected["event_type"] == "AI workshop"
    assert collected["attendees"] == "150"
    assert "objective" not in collected  # the next question is the goal
    assert state_event["missing"][0] == "Goal"


def test_empty_conversations_are_not_listed(client, auth_headers):
    new_conversation(client, auth_headers)  # opening "New event" alone saves a blank chat
    assert client.get("/chat/conversations", headers=auth_headers).json() == []
