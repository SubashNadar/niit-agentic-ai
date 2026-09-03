# ResearchHub

AI-powered Academic Paper Intelligence System: ingests academic PDFs, and answers
natural-language research queries via intelligently-routed RAG / SQL / hybrid retrieval,
with citation-grounding guardrails and human expert handoff.

## Reference docs (read before implementing)

- **[docs/architecture/STRATEGY.md](docs/architecture/STRATEGY.md)** — the technical
  decision record. Picks one concrete approach per concern and the build order. Source of
  truth for *how* things are implemented — follow it rather than re-deciding an approach
  already picked here. Only deviate if a choice is measurably failing eval.
- **[docs/requirements/README.md](docs/requirements/README.md)** — the original problem
  statement and deliverables (*what* to build and why).
- **[specs/001-researchhub-mvp/](specs/001-researchhub-mvp/)** — spec-kit's
  `spec.md`/`plan.md`/`tasks.md`/`data-model.md`/`quickstart.md` for the current MVP slice,
  and **[.specify/memory/constitution.md](.specify/memory/constitution.md)** for the
  project's non-negotiables (hybrid retrieval always dense+sparse+RRF, citation-grounding
  never bypassed, Phase-2 stubs raise `NotImplementedError` — never a silent no-op).
  `/speckit.*` skills (`.claude/skills/speckit-*`) are available for evolving these.
- `docs/requirements/sample_database_schema.sql` — the metadata schema + 6-paper seed
  dataset that the backend's SQLAlchemy models and `scripts/seed_dev_data.py` mirror
  exactly.

## Repo layout

```
src/backend/    FastAPI app (Python 3.12, uv) — models, routing, retrieval, guardrails,
                SSE streaming. See app/services/ for the STRATEGY.md §1–§7 pipeline stages.
src/frontend/   Next.js (App Router, TS, Tailwind) — chat UI + papers browser, consumes
                the backend's SSE contract directly via fetch()+ReadableStream.
tests/backend/  pytest — DB-free unit tests always run; @pytest.mark.db integration tests
                auto-skip unless DATABASE_URL is reachable (docker compose up -d postgres).
tests/frontend/ Vitest + Testing Library + msw.
docs/           architecture + original requirements (see above).
.specify/, specs/, .claude/skills/speckit-*  spec-kit scaffolding (see above).
.claude/agents/ reserved for future code-reviewer / senior-architect subagents — point
                each one at this file + STRATEGY.md so they build/review against the same
                decisions rather than inventing their own conventions.
render.yaml     Render Blueprint: backend web service (Docker) + managed Postgres.
docker-compose.yml   local dev: postgres (pgvector), backend; grobid gated behind
                `--profile ingestion` (Phase-2, unused by MVP code).
```

## MVP-real vs Phase-2-stub line

Everything in `src/backend/app/services/{routing,retrieval,guardrails,streaming}/` and the
`papers`/`query`/`escalations` routers is genuinely real against the seeded 6-paper schema
and runs correctly with **zero API keys** (routing/generation/embeddings fall back to
documented offline behavior when Azure OpenAI (`AZURE_OPENAI_API_KEY`/
`AZURE_OPENAI_ENDPOINT`) is unset — see `app/config.py`). `app/services/ingestion/*`
(GROBID/PyMuPDF/chunking) and
`app/services/integrations/mcp_client.py` are real modules with real signatures that raise
`NotImplementedError` pointing at the relevant STRATEGY.md section — not wired into any
route yet. Cross-encoder rerank, real NLI citation-grounding (MVP uses fuzzy/substring
overlap), ragas/langfuse eval, and Celery/RQ workers are not built. Full table in
`specs/001-researchhub-mvp/plan.md`.

`guardrails-ai` was dropped from backend deps (its transitive install didn't complete in
this environment); `schema_guardrail.py` enforces the response schema with plain Pydantic
instead — re-attempt the real dependency if guardrails-ai's install story improves.

## Local dev

```bash
docker compose up -d postgres
cd src/backend && uv sync && uv run alembic upgrade head && uv run python scripts/seed_dev_data.py
uv run uvicorn app.main:app --reload --port 8000        # http://localhost:8000/health
uv run pytest                                             # 35 tests, DB-free + db-marked

cd src/frontend && npm install
npm run dev                                                # http://localhost:3000, NEXT_PUBLIC_API_URL=http://localhost:8000
npm run test
```

## Deploy

Backend → Render via `render.yaml` (Docker Blueprint + managed Postgres; pgvector enabled
by the `0002_pgvector_chunks` migration through `preDeployCommand`, not a manual step). Set
`AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT`/`MCP_SERVER_URL` and `CORS_ALLOW_ORIGINS`
(the real Vercel prod domain) in the Render dashboard — never commit them.
Frontend → Vercel, zero-config: set Project Root Directory to `src/frontend` and
`NEXT_PUBLIC_API_URL` to the Render backend URL. The browser calls the backend directly
for SSE (no proxy route), so Vercel function duration limits don't apply to it.

## Stack

Python/FastAPI/SQLAlchemy/Alembic/uv, PostgreSQL + pgvector, Next.js/TypeScript/Tailwind,
Azure OpenAI (chat + embeddings, one resource/two deployments, optional/offline-safe
fallback throughout), GitHub spec-kit for spec-driven workflow. See
`docs/architecture/STRATEGY.md` for the full architecture.
