# Implementation Plan: ResearchHub MVP

**Branch**: `001-researchhub-mvp` | **Date**: 2026-08-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-researchhub-mvp/spec.md`

## Summary

Build a runnable, deploy-ready MVP of ResearchHub: a FastAPI backend implementing
two-stage query routing (RAG/SQL/HYBRID/CLARIFY), hybrid dense+sparse retrieval with RRF
fusion over a pgvector-backed Postgres schema, a four-guardrail verification pipeline
(relevance-floor, hallucinated-source, numeric-fidelity, citation-grounding) wired to a
typed SSE streaming endpoint, and a human-escalation queue — plus a Next.js frontend
consuming those exact contracts. Everything marked "real" runs against the seeded
6-paper corpus with zero API keys configured; everything deferred to Phase 2 (GROBID
ingestion, SPECTER2 embeddings, cross-encoder rerank, real NLI grounding, MCP client) is
a loud `NotImplementedError` stub, never a silent no-op. Technical approach is fixed by
`docs/architecture/STRATEGY.md` — this plan sequences and scopes it, it does not
re-derive it.

## Technical Context

**Language/Version**: Python 3.12 (backend, pinned via `uv`), TypeScript/Node 20+
(frontend)

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Alembic, `psycopg[binary]`, pgvector,
pydantic v2 + pydantic-settings, `openai` (as the Azure OpenAI client, for both chat and
embeddings), `llama-index-core` (schema classes only), guardrails-ai (plain-Pydantic
fallback if it fails to build), httpx — backend;
Next.js 15 (App Router), TypeScript, Tailwind — frontend

**Storage**: PostgreSQL 16 with the `pgvector` extension (`pgvector/pgvector:pg16` image
locally, Render managed Postgres in production)

**Testing**: pytest + pytest-asyncio + pytest-cov (backend, DB-free by default,
`@pytest.mark.db` for integration tests); Vitest + Testing Library + msw (frontend)

**Target Platform**: Linux containers — Render (backend, `runtime: docker`), Vercel
(frontend, zero-config Next.js)

**Project Type**: Web application (separate backend + frontend, contract-coupled via
REST + SSE)

**Performance Goals**: First SSE event (`routing_decision`) within 500ms of request
receipt against the seeded corpus; Stage 1 SQL-pattern queries skip the LLM call
entirely for near-instant routing.

**Constraints**: Must run and be fully testable with zero `AZURE_OPENAI_API_KEY`/
`AZURE_OPENAI_ENDPOINT` configured (documented offline fallbacks, never a crash); hybrid
retrieval is always dense+sparse+RRF, never single-mode (Constitution Principle I);
citation-grounding guardrail always runs, never bypassed for latency (Principle II).

**Scale/Scope**: MVP scope is the seeded 6-paper corpus; schema and indexes are built to
scale further but no load/scale testing is in this pass.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Status | Note |
|---|---|---|
| I. Hybrid retrieval always dense+sparse+RRF | PASS | `app/services/retrieval/{sql_retriever,vector_retriever}.py` fuse via RRF; no code path queries pgvector alone. |
| II. Citation-grounding guardrail never bypassed | PASS | `app/services/guardrails/pipeline.py` runs all four guardrails unconditionally on every generation, MVP-simplified (fuzzy overlap) but never skipped. |
| III. Structured response contract | PASS | `app/schemas/query.py` defines the exact shape; `app/services/streaming/events.py` mirrors it for SSE; locked by `tests/backend/test_sse_events_contract.py`. |
| IV. Phase-2 stubs are loud | PASS | `app/services/ingestion/*`, `app/services/integrations/mcp_client.py` raise `NotImplementedError` with STRATEGY.md section references; not imported by any router. |
| V. Confidence gates | PASS | `app/services/routing/router.py` forces `CLARIFY` below 0.6; `app/services/guardrails/pipeline.py` triggers escalation instead of retry-forever. |

No violations requiring Complexity Tracking justification.

## Project Structure

### Documentation (this feature)

```text
specs/001-researchhub-mvp/
├── plan.md              # This file
├── data-model.md         # Phase 1 output: entities, fields, relationships
├── quickstart.md         # Phase 1 output: local dev setup + smoke test
└── tasks.md              # Phase 2 output: ordered, dependency-aware task list
```
`research.md` and `contracts/` are not separately generated: the single upstream
technology decision record (`docs/architecture/STRATEGY.md`) already serves the role of
`research.md`, and the request/response contracts are compact enough to state directly
in `data-model.md` and the route docstrings rather than duplicating them into a
`contracts/` directory of OpenAPI fragments.

### Source Code (repository root)

```text
src/backend/
  pyproject.toml  uv.lock  .python-version  .env.example  Dockerfile  .dockerignore  alembic.ini
  app/
    main.py  config.py  dependencies.py
    db/base.py
    db/models/{paper,chunk,query_log,escalation}.py
    schemas/{paper,query,guardrail}.py
    routers/{health,papers,query,escalations}.py
    services/
      routing/{heuristics,classifier,router}.py
      retrieval/{sql_retriever,vector_retriever,embeddings}.py
      generation/{llm_client,synthesizer}.py
      guardrails/{schema_guardrail,relevance_floor,hallucinated_source,numeric_fidelity,citation_grounding,pipeline}.py
      streaming/{events,stream_query}.py
      ingestion/{grobid_client,pdf_fallback,chunking}.py   # Phase-2 stubs
      integrations/mcp_client.py                            # Phase-2 stub
    core/{logging,exceptions}.py
  scripts/seed_dev_data.py
  alembic/versions/{0001_initial_schema,0002_pgvector_chunks,0003_query_logs_escalations}.py

tests/backend/
  conftest.py
  test_health.py  test_routing_heuristics.py  test_classifier_fallback.py
  test_guardrails_relevance_floor.py  test_guardrails_hallucinated_source.py
  test_guardrails_numeric_fidelity.py  test_sse_events_contract.py
  integration/test_papers_sql_routes.py  integration/test_query_hybrid_flow.py

src/frontend/          # owned by a parallel workstream against this plan's API contracts
  app/  components/  lib/

tests/frontend/         # owned by the same parallel workstream
```

**Structure Decision**: Web application (Option 2) — `src/backend` and `src/frontend`
are independently deployable (Render / Vercel), coupled only through the documented REST
+ SSE contracts, never through shared code or a shared process. `tests/backend` and
`tests/frontend` mirror that split so either half's test suite runs without the other's
toolchain installed.

## Complexity Tracking

*No constitution violations — table intentionally empty.*
