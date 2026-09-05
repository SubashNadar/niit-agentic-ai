# ResearchHub Project Flow

## Product Flow

1. User opens the app.
2. User lands on the cinematic ResearchHub login page.
3. User clicks **Log in with Auth0**.
4. After successful login, the user is redirected to `/ask`.
5. User uploads a PDF using the `+` button.
6. The uploaded PDF appears under **Your papers**.
7. Backend parses the PDF, extracts text and tables, chunks the content, embeds it, and stores it in Postgres.
8. When upload status becomes `ready`, the user asks a question.
9. Query is sent to FastAPI through `/api/v1/query/stream`.
10. Backend routes the query as `SQL`, `RAG`, `HYBRID`, or `CLARIFY`.
11. Backend retrieves matching chunks from the shared corpus and the user's uploaded papers.
12. Backend streams response events to the frontend.
13. Frontend displays route, sources, answer, citations, guardrail status, and confidence.

## What The User Sees

### Start

- Cinematic ResearchHub login page.
- Research-themed background image.
- Auth0 login button.
- No Ask/Papers navigation before login.
- `/ask` and `/papers` redirect back to login until the user is authenticated.

### After Login

- User lands on `/ask`.
- Left rail shows uploaded papers and current session.
- Center area shows question/answer thread.
- Bottom input lets the user ask questions.
- `+` button uploads PDFs.
- **Pipeline detail** shows routing, retrieval, sources, and guardrails.

## Test Input

Example PDF:

```text
test-fixtures/researchhub-upload-test.pdf
```

Example user question:

```text
Which method has the lowest latency and memory usage?
```

## Expected Output

The test PDF contains this table row:

```text
Linear Attention | 31 ms | 0.8 GB | Streaming autoregressive tasks
```

Expected answer:

```text
Linear Attention has the lowest latency and memory usage. It has 31 ms latency and uses 0.8 GB memory.
```

Expected technical trace:

- Route: `RAG`
- Candidate papers: `1`
- Source: `ResearchHub Upload Test Paper`
- Citation: uploaded PDF table chunk
- Rerank: table/exact-match chunk promoted before answer generation
- Answer mode: `fallback` if Azure OpenAI is not configured
- Answer mode: `full_ai` if Auth0 login succeeds and Azure OpenAI is configured
- Final confidence: usually around `75%` for the offline fallback path

## Technical Flow

```text
Browser
  |
  | Auth0 login
  v
Frontend /ask
  |
  | Upload PDF with X-Session-Id
  v
POST /api/v1/uploads
  |
  | Background task
  v
PDF extraction
  |
  | PyMuPDF text + pdfplumber tables
  v
Chunking
  |
  | TEXT chunks + TABLE chunks
  v
Embeddings
  |
  | Azure embeddings or deterministic offline embeddings
  v
Postgres + pgvector
  |
  | User asks question
  v
POST /api/v1/query/stream
  |
  | Router
  v
Route = RAG / SQL / HYBRID / CLARIFY
  |
  | Retrieval
  v
Vector search + keyword search + RRF fusion
  |
  | Rerank
  v
Exact/table/entity match scoring
  |
  | Generation
  v
Azure OpenAI answer or offline fallback answer
  |
  | Guardrails
  v
Citation verification + confidence
  |
  | SSE stream
  v
Frontend displays answer, sources, citations, and trace
```

## Cricket Flow Example

Imagine the uploaded PDF is a cricket report with this table:

```text
Player | Runs | Balls | Strike Rate
Virat Kohli | 82 | 53 | 154.7
Rohit Sharma | 45 | 32 | 140.6
Hardik Pandya | 25 | 12 | 208.3
```

User asks:

```text
Who had the highest strike rate?
```

Expected answer:

```text
Hardik Pandya had the highest strike rate at 208.3.
```

Expected trace:

- Route: `RAG`
- Source: uploaded cricket report PDF
- Retrieved chunk: table row containing `Hardik Pandya | 25 | 12 | 208.3`
- Citation: confirmed
- Final confidence: high if table extraction is clean

## Summary

ResearchHub lets a user log in, upload a document, ask natural-language questions, retrieve exact evidence, and receive citation-grounded answers with a visible technical trace.

## README Problem Statement Status

### Completed Properly

- Academic PDF upload and ingestion for MVP.
- Text and table extraction with PyMuPDF/pdfplumber fallback.
- PostgreSQL metadata storage and pgvector chunk storage.
- Natural-language `/ask` interface with streamed answers.
- RAG, SQL, HYBRID, and CLARIFY routing.
- Hybrid retrieval from structured metadata plus semantic chunks.
- Optional model-backed second-stage reranking after RRF, with offline fallback.
- Uploaded-paper session isolation.
- Citation/source display with confidence and pipeline trace.
- Guardrails for schema, hallucinated source IDs, numeric fidelity, relevance floor, and citation grounding.
- Human handoff API/model for low-confidence or guardrail-failure cases.
- Auth0 login flow, protected `/ask` and `/papers`, token forwarding, backend JWT verification, and Azure-backed `full_ai` answer mode.
- Multi-turn conversation context.
- Documentation, quickstarts, test PDF, and validation status.

### Remaining Later

- GROBID-based structured academic parsing.
- Equation, figure, reference, and affiliation extraction beyond the MVP fallback parser.
- SPECTER2 academic embeddings.
- Real NLI citation entailment verification.
- Formal ragas/langfuse performance evaluation dashboards.
- Celery/RQ background worker queue for larger ingestion workloads.
- Real MCP academic API integrations.
- Rich reviewer UI for expert handoff.
