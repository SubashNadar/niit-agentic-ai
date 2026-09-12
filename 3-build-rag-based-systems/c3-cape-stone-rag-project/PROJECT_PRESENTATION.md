---
marp: true
theme: default
paginate: true
title: ResearchHub Project Presentation
description: PPT-ready Markdown deck for the ResearchHub academic RAG capstone project
---

# ResearchHub

## AI-Powered Academic Paper Intelligence System

Capstone project presentation  
Full-stack RAG, SQL, hybrid retrieval, PDF ingestion, citation guardrails, and human escalation

---

# Problem Statement

Researchers spend large amounts of time reading academic PDFs, comparing methods, checking numbers, and tracing claims back to exact sources.

Traditional keyword search can find matching terms, but it does not:

- Compare concepts across multiple papers
- Understand metadata questions such as author, year, venue, and citations
- Ground every generated claim in a specific source passage
- Detect hallucinated citations or mismatched numeric claims
- Escalate uncertain answers to a human reviewer

ResearchHub solves this by turning a PDF corpus into a conversational, citation-grounded research assistant.

---

# Project Goal

Build an academic paper intelligence platform where a user can:

- Log in securely
- Upload academic PDFs
- Parse, chunk, embed, and store document content
- Ask natural-language research questions
- Automatically route questions to SQL, RAG, HYBRID, or CLARIFY flows
- Retrieve evidence using dense and sparse search
- Generate answers with citations
- Run guardrails before returning the final response
- View sources, confidence, pipeline trace, and escalation status

---

# High-Level User Flow

1. User opens ResearchHub.
2. User logs in through Auth0.
3. User lands on the `/ask` workspace.
4. User uploads one or more academic PDFs.
5. Backend parses the PDFs, extracts text and tables, chunks content, embeds chunks, and stores them.
6. User asks a natural-language question.
7. Backend routes the query and retrieves relevant evidence.
8. Answer is generated, checked by guardrails, and streamed back to the UI.
9. User sees answer, citations, sources, route, confidence, and technical trace.

---

# Architecture Overview

```mermaid
flowchart TB
    U["User / Researcher"] --> FE["Next.js Frontend"]
    FE -->|"REST + SSE"| API["FastAPI Backend"]

    API --> ROUTE["Query Router"]
    ROUTE --> RET["Retrieval Layer"]
    RET --> GEN["Generation Layer"]
    GEN --> GUARD["Guardrails"]
    GUARD --> FE

    API --> INGEST["PDF Ingestion Pipeline"]
    INGEST --> DB[("PostgreSQL + pgvector")]
    RET --> DB

    GEN -. optional .-> AZ["Azure OpenAI"]
    GUARD --> ESC["Escalation Queue"]
```

---

# Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS, lucide-react |
| Backend | FastAPI, Python 3.12, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL, pgvector, full-text search |
| AI / RAG | Azure OpenAI optional, deterministic offline fallbacks, hybrid retrieval |
| PDF Processing | PyMuPDF, pdfplumber, optional GROBID |
| Testing | pytest, Vitest, Testing Library |
| Deployment | Render, Vercel, Docker Compose |
| Auth | Auth0 JWT verification and frontend login flow |

---

# Repository Structure

```text
src/backend/
  app/main.py                       FastAPI app factory and router registration
  app/routers/                      API routes
  app/services/ingestion/           PDF parsing, chunking, embeddings
  app/services/routing/             Query classification and routing
  app/services/retrieval/           SQL, vector, keyword, RRF, reranking
  app/services/generation/          Answer synthesis and LLM fallback logic
  app/services/guardrails/          Citation, schema, relevance, numeric checks
  app/services/streaming/           SSE event orchestration
  app/db/models/                    SQLAlchemy models

src/frontend/
  app/                              Next.js routes
  components/                       App shell, chat UI, panels, dashboards
  lib/                              API client, session, SSE, Auth0 helpers

tests/
  backend/                          pytest coverage
  frontend/                         Vitest coverage
```

---

# Main Backend Entry Point

File: `src/backend/app/main.py`

Responsibilities:

- Creates the FastAPI application
- Configures logging
- Loads application settings
- Adds CORS support
- Registers all API routers

Registered routers:

- `/health`
- `/api/v1/papers`
- `/api/v1/query`
- `/api/v1/uploads`
- `/api/v1/escalations`
- `/api/v1/skills`
- `/api/v1/guards`
- `/api/v1/usage`

---

# Frontend Experience

Primary screens:

- `/login` - Auth0 login experience
- `/overview` - project/workspace summary
- `/ask` - main chat and document question-answering workspace
- `/papers` - uploaded and seeded paper browsing
- `/skills` - user-defined assistant instructions
- `/guards` - user-defined guardrails
- `/usage` - query and usage analytics
- `/settings` - workspace configuration
- `/escalations` - human review records

Core components:

- `AppShell.tsx`
- `ChatWorkspace.tsx`
- `ChatThread.tsx`
- `SessionRail.tsx`
- `AttachTray.tsx`
- `PipelineTraceFeed.tsx`
- `DevToolsDock.tsx`

---

# PDF Upload Flow

Endpoint: `POST /api/v1/uploads`

Flow:

1. Frontend uploads a PDF with `X-Session-Id`.
2. Backend creates a `Paper` row with `upload_status = processing`.
3. Background ingestion starts.
4. GROBID is attempted if configured.
5. If GROBID is unavailable or fails, PyMuPDF/pdfplumber fallback runs.
6. Text, sections, and tables are extracted.
7. Content is chunked into text/table chunks.
8. Each chunk is embedded.
9. Chunks are stored in PostgreSQL with pgvector embeddings.
10. Paper status becomes `ready` or `failed`.

Key file: `src/backend/app/services/ingestion/upload_pipeline.py`

---

# Ingestion Pipeline

```mermaid
flowchart LR
    PDF["PDF Upload"] --> GROBID["Try GROBID"]
    GROBID -->|"success"| SECTIONS["Section-tagged chunks"]
    GROBID -->|"failure/unset"| FALLBACK["PyMuPDF text extraction"]
    FALLBACK --> TEXT["Text chunks"]
    PDF --> TABLES["pdfplumber table extraction"]
    TABLES --> TABLECHUNKS["Table chunks"]
    SECTIONS --> EMBED["Embed chunks"]
    TEXT --> EMBED
    TABLECHUNKS --> EMBED
    EMBED --> DB[("PostgreSQL + pgvector")]
```

Offline safety:

- GROBID is optional.
- Azure embeddings are optional.
- Deterministic fallback embeddings allow local demos without API keys.

---

# Query API Contract

Main endpoints:

- `POST /api/v1/query`
- `POST /api/v1/query/stream`

Request model: `QueryRequest`

- `query`
- `conversation`
- `skill_ids`
- `guard_ids`
- `paper_ids`

Response model: `QueryResponse`

- `answer`
- `citations`
- `confidence`
- `route_used`
- `sources`
- `answer_mode`
- `guardrails`

Key file: `src/backend/app/schemas/query.py`

---

# Query Routing

Routes:

| Route | Purpose |
|---|---|
| `SQL` | Metadata questions such as counts, authors, years, venues |
| `RAG` | Conceptual questions answered from document chunks |
| `HYBRID` | SQL filtering plus RAG retrieval |
| `CLARIFY` | Low-confidence or ambiguous questions |

Routing strategy:

- Fast heuristic checks for obvious cases
- Classifier for less obvious questions
- Confidence gate to avoid guessing
- Uploaded session context can allow RAG for user-specific documents

Key files:

- `src/backend/app/services/routing/router.py`
- `src/backend/app/services/routing/heuristics.py`
- `src/backend/app/services/routing/classifier.py`

---

# Retrieval Flow

For RAG and HYBRID questions:

1. Build a contextual query from recent conversation history.
2. Embed the query.
3. Run dense vector search using pgvector.
4. Run keyword search using PostgreSQL full-text search.
5. Merge ranked results with Reciprocal Rank Fusion.
6. Rerank candidate chunks.
7. Apply relevance floor to remove off-topic chunks.
8. Send final chunks to generation and citation drafting.

Key files:

- `vector_retriever.py`
- `sql_retriever.py`
- `reranker.py`
- `relevance_floor.py`

---

# Hybrid Retrieval

Hybrid retrieval combines structured filtering and semantic retrieval.

Example:

> "Compare attention-efficiency approaches across these papers since 2019."

Flow:

1. Router labels query as `HYBRID`.
2. SQL layer narrows candidate papers by year/topic/author.
3. Vector search finds semantically similar passages.
4. Keyword search catches exact model names, datasets, numbers, and acronyms.
5. RRF fuses both result lists.
6. Reranker promotes exact, table, entity, and numeric matches.

This improves both recall and precision.

---

# Generation Flow

Generation path:

1. Resolve attached user skills.
2. Build prompt using query and retrieved chunks.
3. Generate answer using Azure OpenAI when configured and permitted.
4. Fall back to deterministic local answer generation when Azure is not configured.
5. Build citation drafts from retrieved chunks.
6. Pass generated answer and citation drafts into guardrails.

Key files:

- `src/backend/app/services/generation/synthesizer.py`
- `src/backend/app/services/generation/llm_client.py`
- `src/backend/app/services/generation/skill_resolution.py`

---

# Guardrails

Guardrails run after generation and before the answer is finalized.

Implemented checks:

- Schema validation
- Citation grounding
- Hallucinated source detection
- Numeric fidelity
- Relevance floor
- Custom user guardrails

Outcomes:

- Confirm citations
- Mark citations unverified
- Reduce confidence
- Trigger escalation on repeated or severe failures

Key folder: `src/backend/app/services/guardrails/`

---

# Streaming Response Flow

Endpoint: `POST /api/v1/query/stream`

The backend streams typed Server-Sent Events:

- `routing_decision`
- `retrieval_started`
- `sources_retrieved`
- `token`
- `citation_verified`
- `guardrail_flag`
- `done`

Frontend uses these events to update:

- Route badge
- Source panel
- Live answer text
- Citation status
- Pipeline trace
- Final confidence

Key files:

- `src/backend/app/services/streaming/stream_query.py`
- `src/backend/app/services/streaming/events.py`
- `src/frontend/lib/sse.ts`

---

# End-to-End Query Flow

```mermaid
flowchart TD
    Q["User asks question"] --> CQ["Build contextual query"]
    CQ --> R["Route query"]
    R -->|"SQL"| SQL["Resolve SQL answer"]
    R -->|"RAG/HYBRID"| RET["Retrieve chunks"]
    R -->|"CLARIFY"| C["Ask clarification"]
    RET --> FUSE["Dense + sparse + RRF"]
    FUSE --> RR["Rerank"]
    RR --> RF["Relevance floor"]
    RF --> GEN["Generate answer"]
    GEN --> GR["Run guardrails"]
    GR --> LOG["Record query log"]
    SQL --> LOG
    C --> LOG
    LOG --> SSE["Return REST/SSE response"]
```

---

# Auth and Access Control

Auth0 integration provides login and access-tier gating.

Frontend:

- Uses Auth0 React provider
- Protects `/ask`, `/papers`, and related workspace pages
- Forwards access token to backend

Backend:

- Verifies Auth0 JWTs using JWKS
- Resolves optional current user ID
- Gates premium Azure OpenAI calls
- Falls back gracefully when AI permission or Azure configuration is missing

Important behavior:

- The app still works offline without Azure keys.
- `answer_mode` truthfully reports `full_ai` or `fallback`.

---

# Skills and Guards

Skills:

- User-defined assistant instructions
- Attached to chat requests by `skill_ids`
- Resolved server-side against the current user
- Used during answer generation

Guards:

- User-defined custom checks
- Attached to chat requests by `guard_ids`
- Evaluated alongside built-in guardrails

Frontend support:

- Skills panel
- Guards panel
- Inline `@` mention selection
- Attach tray

---

# Human Escalation

When the system should not confidently answer, it creates an escalation record.

Escalation includes:

- User conversation
- Final answer attempt
- Retrieved sources
- Failed guardrails
- Routing trace
- Suggested reviewer expertise

Integrations:

- Slack-style notification support
- Jira issue creation support

Key files:

- `src/backend/app/db/models/escalation.py`
- `src/backend/app/routers/escalations.py`
- `src/backend/app/services/integrations/notifications.py`
- `src/backend/app/services/integrations/jira_client.py`

---

# Data Model Highlights

Important models:

- `Paper`
- `Author`
- `PaperAuthor`
- `Citation`
- `Chunk`
- `QueryLog`
- `Escalation`
- `Skill`
- `Guard`

Storage design:

- Paper metadata lives in relational tables.
- Chunk text and table content live in chunk rows.
- Embeddings are stored through pgvector.
- Query logs capture route, confidence, latency, retrieved count, tokens, and guardrail results.
- Uploaded papers are scoped by session/user context.

---

# Frontend Workspace Flow

The `/ask` page is the main product surface.

User can:

- Ask questions in a chat thread
- Upload PDFs from the workspace
- Select specific papers as knowledge scope
- Attach skills and guards
- View session history
- Watch context-token usage
- Inspect sources and pipeline trace
- See streaming answers in real time

The UI is built around `ChatWorkspace.tsx`.

---

# Testing Strategy

Backend tests cover:

- Routing heuristics and classifier fallback
- Upload pipeline and chunking
- GROBID wrapper and fallback behavior
- PDF text/table extraction fallback
- Hybrid retrieval and reranking
- Guardrails pipeline
- SSE event contract
- Query logging
- Skills, guards, usage, notifications, Auth0 logic

Frontend tests cover:

- API client behavior
- SSE parsing
- Chat workspace components
- Panels, dashboard, shell, and event logs

---

# Evaluation Harness

The project includes a custom evaluation harness under `src/backend/app/eval/`.

It measures:

- Routing accuracy
- SQL answer correctness
- Retrieval top-1 accuracy
- Mean reciprocal rank
- Guardrail catch rate
- Guardrail false-positive rate

Command:

```bash
cd src/backend
uv run python scripts/run_eval.py
```

The harness can also output JSON for reporting.

---

# Demo Scenario

Test file:

```text
test-fixtures/researchhub-upload-test.pdf
```

Demo question:

```text
Which method has the lowest latency and memory usage?
```

Expected answer:

```text
Linear Attention has the lowest latency and memory usage.
It has 31 ms latency and uses 0.8 GB memory.
```

Expected trace:

- Route: `RAG`
- Source: uploaded PDF
- Citation: table chunk
- Answer mode: `fallback` locally or `full_ai` with Azure

---

# Local Run Commands

Backend and database:

```bash
docker compose up -d postgres
cd src/backend
uv sync
uv run alembic upgrade head
uv run python scripts/seed_dev_data.py
uv run uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd src/frontend
npm install
npm run dev
```

URLs:

- Backend health: `http://localhost:8000/health`
- Frontend app: `http://localhost:3000`

---

# Deployment Plan

Backend:

- FastAPI Docker app
- Render deployment
- Managed PostgreSQL with pgvector
- Alembic migrations

Frontend:

- Next.js application
- Vercel deployment
- Environment variable points frontend to backend API

Local development:

- Docker Compose runs PostgreSQL/pgvector
- Optional GROBID service available through compose profile

---

# Key Strengths

- Real end-to-end full-stack implementation
- Supports PDF upload, parsing, chunking, embedding, retrieval, and answer generation
- Uses intelligent query routing instead of one fixed RAG path
- Combines vector search and keyword search
- Includes citation-grounding and numeric guardrails
- Streams typed events to the frontend
- Works without paid AI keys using offline fallbacks
- Includes Auth0 login and access-tier gating
- Includes tests and evaluation harness
- Designed for extensibility through skills, guards, and integrations

---

# Current Limitations

- Reviewer-facing escalation UI is partial compared with the backend model/API.
- GROBID is optional and must be configured separately.
- Equation and figure extraction are not fully implemented.
- External academic metadata integration is optional and limited.
- Latency benchmarking is not fully automated.
- Full production observability dashboards are planned but not complete.

These are clear next-step opportunities rather than hidden gaps.

---

# Future Enhancements

- Rich human-review dashboard for escalations
- Formal latency and quality dashboards
- Deeper GROBID bibliography persistence
- Equation and figure extraction
- Stronger citation entailment with dedicated NLI models
- More academic API integrations
- Celery/RQ queue for large ingestion workloads
- Organization-level user and corpus management
- Exportable literature review reports

---

# Conclusion

ResearchHub is a citation-grounded academic RAG platform that helps researchers move from static PDFs to conversational evidence discovery.

The project demonstrates:

- Full-stack product flow
- Real document ingestion
- Intelligent query routing
- Hybrid retrieval
- Guarded answer generation
- Streaming UX
- Authenticated workspace experience
- Testable and extensible architecture

It is a practical foundation for trustworthy research assistance.

---

# Appendix: Code Map for Presentation

| Feature | Important Files |
|---|---|
| App startup | `src/backend/app/main.py` |
| Query API | `src/backend/app/routers/query.py` |
| Streaming pipeline | `src/backend/app/services/streaming/stream_query.py` |
| Query schemas | `src/backend/app/schemas/query.py` |
| Upload API | `src/backend/app/routers/uploads.py` |
| PDF ingestion | `src/backend/app/services/ingestion/upload_pipeline.py` |
| Chunking | `src/backend/app/services/ingestion/chunking.py` |
| Routing | `src/backend/app/services/routing/` |
| Retrieval | `src/backend/app/services/retrieval/` |
| Generation | `src/backend/app/services/generation/` |
| Guardrails | `src/backend/app/services/guardrails/` |
| Frontend shell | `src/frontend/components/AppShell.tsx` |
| Chat workspace | `src/frontend/components/ChatWorkspace.tsx` |
| API client | `src/frontend/lib/api.ts` |

---

# Appendix: Suggested PPT Narration

1. Start with the researcher pain point.
2. Show the product flow: login, upload, ask, answer.
3. Explain why routing matters: not every question should go to the same pipeline.
4. Walk through ingestion: parse, chunk, embed, store.
5. Walk through retrieval: SQL, vector, keyword, RRF, rerank.
6. Emphasize guardrails: citations, numbers, schema, relevance.
7. Show the UI screens and streaming trace.
8. Run the demo question against the test PDF.
9. Close with strengths, limitations, and future work.

