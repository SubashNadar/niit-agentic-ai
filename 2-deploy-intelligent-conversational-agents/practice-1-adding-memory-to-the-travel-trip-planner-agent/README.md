## Project Context

In earlier practice, your **Travel & Trip Planner Agent** became intelligent — it could classify and route queries such as **booking**, **cancellation**, or **general inquiries** using LCEL pipelines.  
However, the agent still suffered from amnesia — it forgot everything after each response.

In this practice, you will enable **short-term memory** for your agent so it can hold meaningful **multi-turn conversations**. Your upgraded agent will now **remember user details** like destination, duration, and preferences across messages in the same session.

---

## Problem Statement

Extend your **Travel & Trip Planner Agent** into a **stateful conversational agent** that remembers trip details across multiple turns using **LangChain Expression Language (LCEL)** components.  
Your agent should maintain context within the same session but start fresh for new sessions.  
You will complete **two main tasks**:

---

### **Task 1 — Create a Memory-Aware Prompt**

#### Goal  
Build a prompt that can accept and display conversation history using `MessagesPlaceholder` to make the agent memory-aware.

#### Requirements  
1. Create a `ChatPromptTemplate` that includes a system message, a `MessagesPlaceholder` for chat history, and a user input placeholder.

2. Test the prompt with manually created chat history to verify that conversation history is correctly inserted into the prompt.

3. Ensure the prompt structure allows the LLM to access and reference previous conversation turns when generating responses.

---

### **Task 2 — Build a Stateful Trip Planner API**

#### Goal  
Create a FastAPI-based AI agent that remembers trip details across turns within the same session using `RunnableWithMessageHistory`.

#### Requirements  
1. Implement a session management function that returns a unique chat message history for each session ID, initializing it if it doesn't already exist.

2. Create a `ChatPromptTemplate` that includes a `MessagesPlaceholder` for chat history to enable memory-aware conversations.

3. Build a core LCEL chain that combines the prompt with the LLM.

4. Wrap the core chain using `RunnableWithMessageHistory` to enable automatic memory management per session, configuring the input and history message keys appropriately.

5. Create a FastAPI endpoint `/new-session` that generates and returns a unique session ID for each new chat.

6. Create a FastAPI endpoint `/chat` that accepts user input and session ID, invokes the stateful chain with the appropriate configuration, and returns the session ID, user input, and agent's response.

---

## Evaluation Criteria

Ensure you evaluate your solution against the below criteria:

1. **LLM Initialization**: Make sure the ChatOpenAI model is initialized with the correct model name, API key, and base URL for consistent behavior across sessions.
2. **Memory Prompting**: Ensure the prompt correctly uses MessagesPlaceholder to include chat history and maintain continuity in travel-related conversations.
3. **Session Handling**: Make sure get_session_history correctly creates and retrieves ChatMessageHistory objects for unique session IDs.
4. **Stateful Chain**: Ensure RunnableWithMessageHistory is properly configured to pass session-specific memory and preserve conversation state.
5. **FastAPI Endpoints**: Make sure /new-session generates valid UUIDs and /chat correctly accepts input, session_id, and returns model responses tied to the correct session.
6. **Manual Memory Demo**: Ensure the memory-aware prompt in trip_memory_prompt.py correctly appends HumanMessage and AIMessage entries to simulate persistent conversation context

---

## Project Structure

```
practice-1-adding-memory-to-the-travel-trip-planner-agent/
├── pyproject.toml
├── README.md
├── .env.example
├── src/
│   └── travel_planner/
│       ├── __init__.py
│       ├── config.py        # env loading + cached ChatOpenAI factory
│       ├── prompts.py       # shared MEMORY_AWARE_PROMPT
│       ├── session.py       # per-session ChatMessageHistory store
│       ├── memory_demo.py   # Task 1 — /trip_chat FastAPI app
│       └── stateful_agent.py# Task 2 — /new-session & /chat FastAPI app
└── tests/
    ├── __init__.py
    ├── test_prompts.py
    ├── test_session.py
    └── test_memory_demo.py
```

### Module responsibilities

| Module                | Responsibility                                                              |
| --------------------- | --------------------------------------------------------------------------- |
| `config`              | Loads `.env`, validates `GEMINI_API_KEY`, returns a cached `ChatOpenAI`.    |
| `prompts`             | Defines the single source-of-truth `ChatPromptTemplate` with history.       |
| `session`             | Owns the `store` dict and the `get_session_history` factory.                |
| `memory_demo`         | FastAPI app demonstrating manual chat-history appending on `/trip_chat`.    |
| `stateful_agent`      | FastAPI app wrapping the LCEL chain with `RunnableWithMessageHistory`.      |

### Running the apps

From the project root, with `PYTHONPATH=src` (or after `pip install -e .`):

```bash
# Task 1 – Memory-Aware Prompt Demo
uvicorn travel_planner.memory_demo:app --reload --port 8000

# Task 2 – Stateful Travel & Trip Planner Agent
uvicorn travel_planner.stateful_agent:app --reload --port 8001
```

Or, using the console scripts defined in `pyproject.toml`:

```bash
memory-demo       # launches the Task 1 app on :8000
stateful-agent    # launches the Task 2 app on :8000
```

### Resilience & offline mode

Gemini sometimes returns `503 This model is currently experiencing high
demand`. To make the agents robust to those transient failures:

* The `ChatOpenAI` client is constructed with `max_retries=5` (override
  with `GEMINI_MAX_RETRIES`) and a 60 s timeout (`GEMINI_TIMEOUT_SECONDS`).
* The `/trip_chat` and `/chat` endpoints wrap the LLM call in an
  additional short retry loop with exponential backoff. When all
  retries are exhausted, the endpoint returns a clean `503` (or `500`)
  with a `"The travel assistant is temporarily unavailable"` message
  instead of crashing the worker.

For demos, CI, and offline development, set `TRAVEL_PLANNER_OFFLINE=1`
to swap Gemini for a deterministic echo LLM (`OfflineEchoLLM`). The
memory / prompt / chain code paths are identical in both modes, so you
can exercise the API end-to-end without any network access:

```bash
TRAVEL_PLANNER_OFFLINE=1 uvicorn travel_planner.stateful_agent:app --reload
```

### Example flow (Task 2)

```bash
# 1) Create a session
curl -X POST http://localhost:8001/new-session
# → {"session_id": "5a9e...-...-..."}

# 2) Chat with the agent (replace the session id)
curl -X POST http://localhost:8001/chat \
  -H 'Content-Type: application/json' \
  -d '{"input": "I'm planning a 7-day trip to Italy in September.", "session_id": "<id>"}'

# 3) Continue the conversation — the agent remembers step 2
curl -X POST http://localhost:8001/chat \
  -H 'Content-Type: application/json' \
  -d '{"input": "What about vegetarian restaurants?", "session_id": "<id>"}'
```


