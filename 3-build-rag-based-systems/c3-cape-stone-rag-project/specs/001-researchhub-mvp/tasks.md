---

description: "Task list for ResearchHub MVP backend implementation"
---

# Tasks: ResearchHub MVP

**Input**: Design documents from `specs/001-researchhub-mvp/` (plan.md, data-model.md,
quickstart.md) plus `docs/architecture/STRATEGY.md`

**Tests**: Included — the spec's acceptance scenarios and the constitution's contract
guarantees require them (SSE contract, guardrail behavior, offline fallback).

**Organization**: Tasks are grouped by user story from `spec.md`, matching the ordered
build sequence in the implementation plan.

## Path Conventions

Web application: `src/backend/`, `src/frontend/`, `tests/backend/`, `tests/frontend/`.
This task list covers only `src/backend/` and `tests/backend/` (the frontend is a
parallel workstream against the same contracts).

## Phase 1: Setup

- [x] T001 Install spec-kit (`specify-cli`), run `specify init --here --force
      --non-interactive --integration claude --script sh --ignore-agent-tools`
- [x] T002 `.gitignore` additions, `render.yaml`, `docker-compose.yml` at repo root
- [x] T003 [P] `src/backend/` directory tree per `plan.md`'s Project Structure section
- [x] T004 `uv init` + `.python-version` (3.12) + `uv add` the exact dependency list
      from STRATEGY-derived plan §3.6

## Phase 2: Foundational (Blocking Prerequisites)

- [x] T005 `app/config.py` — pydantic-settings: `DATABASE_URL`, `AZURE_OPENAI_API_KEY`,
      `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_VERSION`,
      `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`, `AZURE_OPENAI_CHAT_DEPLOYMENT`,
      `MCP_SERVER_URL` (all optional except `DATABASE_URL`)
- [x] T006 `app/db/base.py` — `Base`, engine, `SessionLocal`
- [x] T007 [P] `app/db/models/paper.py` — Paper/Author/PaperAuthor/Keyword/PaperKeyword/Citation
- [x] T008 [P] `app/db/models/chunk.py` — Chunk (pgvector column, tsvector computed column)
- [x] T009 [P] `app/db/models/query_log.py`, `app/db/models/escalation.py`
- [x] T010 `alembic/versions/0001_initial_schema.py` (mirrors sample SQL + `is_latest_version`)
- [x] T011 `alembic/versions/0002_pgvector_chunks.py` (`CREATE EXTENSION vector`, chunks table, HNSW+GIN)
- [x] T012 `alembic/versions/0003_query_logs_escalations.py`
- [x] T013 `app/dependencies.py` — `get_db`, `get_settings`
- [x] T014 `app/core/logging.py`, `app/core/exceptions.py`
- [x] T015 `app/main.py` — app factory, CORS incl. `allow_origin_regex` for `*.vercel.app`
- [x] T016 `docker-compose.yml` postgres up; `alembic upgrade head`; `scripts/seed_dev_data.py`
- [x] T017 `tests/backend/conftest.py` — `@pytest.mark.db` auto-skip fixture pinging `DATABASE_URL`

**Checkpoint**: Schema live, seeded, app boots, `/health` reachable.

---

## Phase 3: User Story 1 - Ask a conceptual question, get a cited streamed answer (P1) 🎯 MVP

**Independent Test**: `POST /api/v1/query/stream` against seeded corpus with zero API
keys emits the full ordered SSE event sequence.

### Tests

- [x] T018 [P] [US1] `tests/backend/test_sse_events_contract.py` — exact event
      names/field keys, written against `events.py`'s Pydantic models
- [x] T019 [P] [US1] `tests/backend/integration/test_query_hybrid_flow.py` (`@pytest.mark.db`)

### Implementation

- [x] T020 [P] [US1] `app/services/routing/heuristics.py` — Stage 1 regex SQL short-circuit
- [x] T021 [P] [US1] `app/services/routing/classifier.py` — Stage 2 LLM classifier + offline keyword fallback
- [x] T022 [US1] `app/services/routing/router.py` — orchestrates Stage 1→2, confidence gate (<0.6 → CLARIFY)
- [x] T023 [P] [US1] `app/services/retrieval/embeddings.py` — OpenAI embedding call + deterministic offline fallback
- [x] T024 [P] [US1] `app/services/retrieval/vector_retriever.py` — pgvector cosine search
- [x] T025 [P] [US1] `app/services/retrieval/sql_retriever.py` — full-text + metadata search, RRF fusion with vector results
- [x] T026 [P] [US1] `app/services/generation/llm_client.py` — Azure OpenAI chat call + stub token stream fallback
- [x] T027 [US1] `app/services/generation/synthesizer.py` — builds `{answer, citations[]}` from retrieved chunks
- [x] T028 [US1] `app/services/guardrails/{schema_guardrail,relevance_floor,hallucinated_source,numeric_fidelity,citation_grounding,pipeline}.py`
- [x] T029 [US1] `app/services/streaming/events.py` — Pydantic event models + `to_sse_line`
- [x] T030 [US1] `app/services/streaming/stream_query.py` — orchestrates routing→retrieval→generation→guardrails as an SSE generator
- [x] T031 [US1] `app/schemas/query.py`, `app/schemas/guardrail.py`
- [x] T032 [US1] `app/routers/query.py` — `POST /api/v1/query`, `POST /api/v1/query/stream`

**Checkpoint**: Streaming query endpoint fully functional against seeded corpus, offline-safe.

---

## Phase 4: User Story 2 - Metadata question via SQL/HYBRID route (P1)

**Independent Test**: `POST /api/v1/query` "How many papers were published in 2019?" →
`route_used: "SQL"`, count = 2.

- [x] T033 [US2] Extend `app/services/routing/heuristics.py` regex set (how many / list
      all authors of / what venue / citation count for) — covered by T020
- [x] T034 [US2] Verify `sql_retriever.py` supports the Stage 3 hybrid flow: SQL narrows
      candidate `paper_id`s before vector search is constrained to that set — covered by T025
- [x] T035 [P] [US2] `tests/backend/test_routing_heuristics.py`

**Checkpoint**: SQL and HYBRID routes verified against seeded data counts.

---

## Phase 5: User Story 3 - Browse papers with filters (P2)

### Tests

- [x] T036 [P] [US3] `tests/backend/integration/test_papers_sql_routes.py` (`@pytest.mark.db`)

### Implementation

- [x] T037 [P] [US3] `app/schemas/paper.py`
- [x] T038 [US3] `app/routers/papers.py` — `GET /api/v1/papers` (filters: year, venue,
      author, keyword) + `GET /api/v1/papers/{paper_id}` (404 on missing)
- [x] T039 [US3] `app/routers/health.py` — `GET /health`
- [x] T040 [P] [US3] `tests/backend/test_health.py`

**Checkpoint**: Paper catalog browsable and filterable.

---

## Phase 6: User Story 4 - Human escalation queue (P2)

- [x] T041 [P] [US4] `app/routers/escalations.py` — `GET /api/v1/escalations`,
      `POST /api/v1/escalations/{id}/resolve`
- [x] T042 [US4] Wire `app/services/guardrails/pipeline.py` escalation trigger (guardrail
      fail after one regen attempt) to insert an `Escalation` row with the full handoff packet

**Checkpoint**: Escalation queue created on guardrail failure and manageable via API.

---

## Phase 7: Guardrail unit tests (cross-cutting, maps to constitution Principle II)

- [x] T043 [P] `tests/backend/test_guardrails_relevance_floor.py`
- [x] T044 [P] `tests/backend/test_guardrails_hallucinated_source.py`
- [x] T045 [P] `tests/backend/test_guardrails_numeric_fidelity.py`
- [x] T046 [P] `tests/backend/test_classifier_fallback.py` — offline keyword-classification path, no API key

---

## Phase 8: Phase-2 stubs (constitution Principle IV — loud, never silent)

- [x] T047 [P] `app/services/ingestion/{grobid_client,pdf_fallback,chunking}.py` —
      `NotImplementedError` + STRATEGY.md §1/§2 docstring references
- [x] T048 [P] `app/services/integrations/mcp_client.py` — `NotImplementedError` +
      STRATEGY.md §7 docstring reference
- [x] T049 Confirm neither module is imported by any router (grep check in CI/review)

---

## Phase 9: Polish & Deploy Parity

- [x] T050 [P] `src/backend/Dockerfile`, `.dockerignore` per plan §3.7
- [x] T051 `uv run ruff check .` clean
- [x] T052 `uv run pytest` green (DB-free always; db-marked once postgres is up)
- [x] T053 `docker build -f src/backend/Dockerfile src/backend` succeeds (Render parity)
- [x] T054 `curl localhost:8000/health` → `db: ok`; full SSE sequence manually verified

---

## Dependencies & Execution Order

- Phase 1 (Setup) → Phase 2 (Foundational, blocks everything) → Phases 3–6 (user
  stories; 3 and 4 share the routing/retrieval foundation and were built together since
  HYBRID execution literally depends on both) → Phase 7 (guardrail unit tests, can run
  alongside 3–6 since guardrails are foundational-adjacent) → Phase 8 (stubs, independent
  of everything else) → Phase 9 (polish/verification, last).
- Within Phase 3: routing (T020–022) → retrieval (T023–025) → generation (T026–027) →
  guardrails (T028) → streaming (T029–030) → schemas/router (T031–032), each depending on
  the previous since the SSE generator orchestrates all of them.

## Notes

- All tasks above are complete for this implementation pass; this file is retained as
  the durable record of what was built and in what order, per the constitution's
  "spec-driven" development workflow principle.
- `tests/frontend/` and `src/frontend/*` tasks are intentionally absent — owned by a
  parallel workstream against this plan's `data-model.md`/SSE contracts.
