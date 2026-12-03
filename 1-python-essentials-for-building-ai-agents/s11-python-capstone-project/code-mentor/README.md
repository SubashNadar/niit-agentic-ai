# Code Mentor — Your AI Pair Programmer

An intelligent coding companion that helps developers **understand code**, **debug issues**, **improve implementations**, and learn **best practices** through a FastAPI backend powered by Gemini or local Ollama models.

Built for the **Python Capstone (Sprint 11+)** scenario described in [Code Mentor.md](../Code%20Mentor.md).

---

## What This Project Does

| Capability | Description |
|------------|-------------|
| **Multi-language analysis** | Python, Java, JavaScript, TypeScript, Go, and more |
| **Mentoring actions** | `explain`, `debug`, `improve`, `best_practices`, `full_review` |
| **Experience levels** | Tailors depth for `beginner`, `intermediate`, `advanced` |
| **Text & file input** | JSON body or file upload |
| **Pre-checks** | Python `ast` syntax validation before LLM calls |
| **Personalization** | Tracks languages and feedback style per `user_id` |
| **LLM fallback chain** | Gemini → Ollama → mock (for offline dev) |

---

## Architecture

```
code-mentor/
├── pyproject.toml         # Dependencies (managed by uv)
├── uv.lock                # Locked dependency versions
├── app/
│   ├── main.py              # FastAPI app, CORS, health
│   ├── config.py            # Settings from .env
│   ├── models/schemas.py    # Pydantic request/response models
│   ├── routes/
│   │   ├── mentor.py        # /analyze, /analyze/file
│   │   └── feedback.py      # /feedback, /profile/{user_id}
│   ├── services/
│   │   ├── llm.py           # Gemini & Ollama clients
│   │   ├── mentor.py        # Prompt building & analysis orchestration
│   │   └── user_profile.py  # In-memory personalization store
│   └── utils/code_parser.py # Language detection, syntax checks
└── tests/                   # pytest + FastAPI TestClient
```

**Data flow**

1. Client sends code (text or file) with `action` and `experience_level`.
2. `code_parser` runs lightweight validation (e.g. Python syntax).
3. `MentorService` builds a structured prompt including user profile hints.
4. `LLMClient` calls Gemini (or Ollama on failure), parses JSON response.
5. Structured `AnalyzeResponse` returns summary, explanation, issues, snippets, etc.
6. Feedback updates the user profile for future sessions.

---

## Setup

### Prerequisites

- **[uv](https://docs.astral.sh/uv/)** — install: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` (Windows) or `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux)
- **Python 3.10+** (uv can install one for you: `uv python install 3.12`)
- (Optional) [Google AI Studio](https://aistudio.google.com/) API key for Gemini
- (Optional) [Ollama](https://ollama.com/) running locally for private/offline models

### 1. Install dependencies

From the project root:

```powershell
cd code-mentor
uv sync --all-groups
```

`uv sync` creates `.venv`, resolves dependencies from `pyproject.toml`, and writes `uv.lock`. Use `--all-groups` to include dev tools (pytest, httpx).

| Task | Command |
|------|---------|
| Install / update deps | `uv sync --all-groups` |
| Add a package | `uv add <package>` |
| Add dev dependency | `uv add --dev <package>` |
| Run API (reload) | `uv run uvicorn app.main:app --reload --port 8000` |
| Run tests | `uv run pytest -v` |

### 2. Configure environment

```powershell
copy .env.example .env
```

Edit `.env`:

| Variable | Purpose |
|----------|---------|
| `GEMINI_API_KEY` | Authenticate Gemini API (primary provider) |
| `GEMINI_MODEL` | Model id, e.g. `gemini-2.0-flash` |
| `OLLAMA_BASE_URL` | Local Ollama server, default `http://localhost:11434` |
| `OLLAMA_MODEL` | Model name, e.g. `llama3.2` |
| `OLLAMA_MODEL_PATH` | Optional path hint for local model files (ops/docs) |
| `APP_HOST` / `APP_PORT` | Server bind address |

At least one of **Gemini** or **Ollama** should be configured for live AI responses. Without both, the API still runs and returns a **mock** analysis for development.

### 3. Run the server & UI

Development (auto-reload):
Starting the server from code-mentor on port 8000
```powershell
uv run uvicorn app.main:app --reload --port 8000
```

Production-style (no reload):

```powershell
uv run uvicorn app.main:app --port 8000
```

- **Interactive Web UI Dashboard:** http://127.0.0.1:8000/ — Dynamic, glassmorphic dark-themed pairing dashboard. Paste source code or drop files directly to request full code reviews, refactoring guides, bug investigations, concepts explanations, or best practice checklists. Includes built-in star rating forms linked to developer ID preferences.
- **Swagger OpenAPI Docs:** http://127.0.0.1:8000/docs
- **Health check status:** http://127.0.0.1:8000/health

### 4. Run tests

```powershell
uv run pytest -v

to get the code coverage : uv add pytest-cov
```

---

## API Usage

### Analyze code (JSON)

`POST /api/v1/analyze`

```json
{
  "code": "def divide(a, b):\n    return a / b",
  "language": "python",
  "action": "debug",
  "experience_level": "beginner",
  "user_id": "dev-001",
  "context": "Getting ZeroDivisionError on empty input"
}
```

**Actions:** `explain` | `debug` | `improve` | `best_practices` | `full_review`

### Analyze uploaded file

`POST /api/v1/analyze/file` (multipart/form-data)

| Field | Type | Description |
|-------|------|-------------|
| `file` | file | Source code file (UTF-8) |
| `action` | string | Mentor action |
| `experience_level` | string | `beginner` / `intermediate` / `advanced` |
| `language` | string | Optional; auto-detected from extension |
| `user_id` | string | Optional, for personalization |
| `context` | string | Optional error message or goal |

### Submit feedback

`POST /api/v1/feedback`

```json
{
  "user_id": "dev-001",
  "rating": 5,
  "helpful": true,
  "preferred_style": "concise",
  "comment": "Improved code suggestion was very helpful"
}
```

### Get user profile

`GET /api/v1/profile/{user_id}`

Returns languages used, preferred explanation style, and average rating.

---

## Example (curl)

```bash
curl -X POST http://127.0.0.1:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d "{\"code\":\"for i in range(10): print(i)\",\"language\":\"python\",\"action\":\"explain\",\"experience_level\":\"beginner\"}"
```

---

## Design Decisions

1. **Structured JSON from the LLM** — Easier to validate with Pydantic and stable for clients than free-form markdown.
2. **Gemini first, Ollama second** — Cloud quality by default; local/private fallback per capstone requirements.
3. **In-memory profiles** — Simple prototype for “learns style over time”; swap for Redis/DB in production.
4. **Python AST pre-check** — Catches syntax errors cheaply before spending tokens.
5. **Mock provider** — Enables CI and local work without API keys.

---

## Ollama Quick Start (optional)

```bash
ollama pull qwen2:7b
ollama serve
```

Ensure `.env` has `OLLAMA_BASE_URL=http://localhost:11434` and `OLLAMA_MODEL=llama3.2`.

---

## Project Alignment (Capstone)

| Requirement | Implementation |
|-------------|----------------|
| FastAPI backend | `app/main.py`, modular routes |
| Pydantic validation | `app/models/schemas.py` |
| LLM integration | `app/services/llm.py` (Gemini + Ollama) |
| Context awareness | `context` field, experience level, user profile |
| Error handling | LLM fallback, HTTP 4xx, structured issues |
| Unit tests | `tests/test_mentor.py` |
| dotenv / requests / uvicorn | `pyproject.toml`, `.env.example`, managed with **uv** |

---

## License

Educational capstone project — NIIT Agentic AI course.
