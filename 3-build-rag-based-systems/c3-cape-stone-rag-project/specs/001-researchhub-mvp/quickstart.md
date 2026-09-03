# Quickstart: ResearchHub MVP (backend)

Local dev setup and a smoke test proving the MVP line in `plan.md` actually runs. No
API keys required — see "Running with zero API keys" below.

## Prerequisites

- Docker Desktop (for Postgres/pgvector; GROBID is gated behind the `ingestion` compose
  profile and is not needed for the MVP)
- `uv` (Python package/venv manager) — `uv python install 3.12` if 3.12 isn't already
  available; the backend pins 3.12 explicitly regardless of the system's default Python.

## 1. Start Postgres

```bash
docker compose up -d postgres
docker compose ps   # wait for "healthy"
```

## 2. Install backend dependencies

```bash
cd src/backend
uv sync
```

## 3. Configure environment

```bash
cp .env.example .env
# Leave AZURE_OPENAI_API_KEY / AZURE_OPENAI_ENDPOINT unset to exercise the offline
# fallback path, or set them (+ deployment names) to exercise real LLM
# routing/generation/embeddings against your Azure OpenAI resource.
```

## 4. Run migrations

```bash
uv run alembic upgrade head
```
This creates the full schema (`0001_initial_schema`), enables the `vector` extension and
creates the `chunks` table + HNSW/GIN indexes (`0002_pgvector_chunks`), and creates
`query_logs`/`escalations` (`0003_query_logs_escalations`).

## 5. Seed sample data

```bash
uv run python scripts/seed_dev_data.py
```
Inserts the exact 6 papers / 10 authors / keywords / citations from
`docs/requirements/sample_database_schema.sql`, plus one abstract `Chunk` per paper. If
Azure OpenAI is configured, abstracts are embedded via the
`AZURE_OPENAI_EMBEDDING_DEPLOYMENT` deployment (`text-embedding-3-small` by default);
otherwise a deterministic fallback vector is generated (seeded from a hash of the text) so
retrieval is still exercisable offline — see the comment in `seed_dev_data.py` for details.

## 6. Run the app

```bash
uv run uvicorn app.main:app --reload --port 8000
```

## 7. Smoke test

```bash
curl localhost:8000/health
# {"status":"ok","db":"ok"}

curl localhost:8000/api/v1/papers?year=2022
# → exactly FlashAttention (the one seeded 2022 paper)

curl -N -X POST localhost:8000/api/v1/query/stream \
  -H "Content-Type: application/json" \
  -d '{"query":"compare attention efficiency approaches"}'
# → ordered SSE events: routing_decision, retrieval_started, sources_retrieved,
#   token* , citation_verified*, done
```

## Running with zero API keys

This is the expected grading/demo environment. Verify explicitly:

```bash
unset AZURE_OPENAI_API_KEY AZURE_OPENAI_ENDPOINT
uv run uvicorn app.main:app --port 8000 &
curl -X POST localhost:8000/api/v1/query -H "Content-Type: application/json" \
  -d '{"query":"how many papers were published in 2019?"}'
# Stage 1 regex routes this straight to SQL — no LLM call at all, works identically
# with or without keys.

curl -X POST localhost:8000/api/v1/query -H "Content-Type: application/json" \
  -d '{"query":"compare attention efficiency approaches"}'
# Stage 2 classifier falls back to keyword heuristics (app/services/routing/classifier.py);
# generation falls back to a clearly-labeled stub token stream
# (app/services/generation/llm_client.py). Response still conforms to the full
# {answer, citations[], confidence, route_used, sources[]} schema.
```

## Tests

```bash
uv run pytest                          # DB-free tests only if postgres isn't up
docker compose up -d postgres
uv run pytest                          # full suite including @pytest.mark.db tests
uv run ruff check .
```

## Docker parity check (Render deploy simulation)

```bash
docker build -f src/backend/Dockerfile src/backend
```
Should succeed with no build errors — this is what Render builds on deploy.
