# ResearchHub — Handover

**Date:** 2026-09-03
**From:** Subash (subashnadar0209@gmail.com)
**Repo:** `origin/main` (ssh://git@myrepos.stackroute.niit.com:10021/subash/c3-cape-stone-rag-project.git)

This file is the entry point for picking up this project. Read this first, then
`CLAUDE.md` (repo layout + stack + deploy) and `docs/architecture/STRATEGY.md` (the
technical decision record — *why* things are built the way they are).

## Is it running right now?

**No.** Both dev servers were stopped after the last verification pass. Only the
Postgres Docker container is left running. To bring it up:

```bash
# Easiest: double-click run_app.bat (Windows) — starts Postgres, migrates, seeds,
# and opens both servers + the browser automatically.

# Or manually:
docker compose up -d postgres
cd src/backend && uv sync && uv run alembic upgrade head && uv run python scripts/seed_dev_data.py
uv run uvicorn app.main:app --reload --port 8000   # http://localhost:8000/health

cd src/frontend && npm install
npm run dev                                          # http://localhost:3000
```

No API keys are required — the app is fully functional offline (see "Offline-safe by
default" below). See **Prerequisites** below for what needs installing first, and
`specs/001-researchhub-mvp/quickstart.md` for the full smoke-test walkthrough.

## What this project is

AI-powered Academic Paper Intelligence System: ingest academic PDFs, answer
natural-language research questions via intelligently-routed RAG/SQL/hybrid retrieval,
with citation-grounding guardrails and human-expert handoff for anything the system
can't confidently answer. Built spec-kit-driven (`specs/`, `.specify/memory/constitution.md`
holds the project's non-negotiables — read it before changing retrieval, guardrails, or
the Phase-2-stub boundary).

Stack: FastAPI/SQLAlchemy/Alembic/uv (Python 3.12) + PostgreSQL/pgvector on the backend;
Next.js (App Router)/TypeScript/Tailwind 4 on the frontend, talking to the backend
directly via SSE (no proxy route). Azure OpenAI for chat + embeddings — entirely
optional; every code path has a documented offline fallback.

## Completed work

Everything below is real, implemented, and test-covered — not scaffolding. **None of it
is committed yet** (see "Before you push" below) — this handover commit is the first
commit since the initial repo scaffold.

1. **Spec 001 — MVP core** (`specs/001-researchhub-mvp/`): routing (regex → classifier →
   LLM-assisted), hybrid dense+sparse retrieval with RRF fusion, citation-grounding
   guardrails (fuzzy/substring overlap — real NLI is a documented Phase-2 stub),
   SSE streaming query endpoint, papers browse/detail API. Runs correctly with zero API
   keys.
2. **Spec 002 — User paper upload** (`specs/002-user-paper-upload/`): real PDF
   ingestion (PyMuPDF + pdfplumber fallback), session-scoped uploads
   (`X-Session-Id` header), session isolation enforced at the query layer (a real bug
   here — session A's uploads leaking into shared corpus listings/SQL counts — was
   found and fixed; see `specs/002-user-paper-upload/data-model.md` amendments).
3. **Spec 003 — Auth0 access-tier gating** (`specs/003-auth0-access-tier/`): cost-control
   gate, not an access-control gate — logged-out or unpermitted users get the full
   offline fallback answer, never an error or login wall (Constitution Principle VII,
   "fails open in both directions"). Backend verifies Auth0 JWTs (RS256/JWKS, no client
   secret needed). **27/28 tasks done — the one remaining item is a live browser
   login check**, see Pending below.
4. **Frontend redesign** — `ChatWorkspace.tsx` (conversation thread + session rail +
   context meter + paper upload picker) replaced the old single-shot `QueryChat.tsx`.
   Real code, not a mockup.
5. **"Citation Index" visual theme** — full reskin (teal/ink palette, Archivo/Source
   Sans 3/JetBrains Mono, "index tab" card motif) applied across the whole frontend,
   `app/globals.css` token system, light+dark via `prefers-color-scheme`.
6. **Real token-based context meter** — the session context meter used to be a flat
   "6 exchanges" proxy. It now reflects real measured token usage: the backend
   estimates tokens (chars/4 heuristic — no tokenizer dependency installed) for the
   actual query + retrieved-context + answer text of every exchange and reports it as
   `context_tokens` on the SSE `done` event; the frontend sums it across the session
   against a 4200-token budget. See `docs/architecture/STRATEGY.md` §6 for the
   updated wire contract.

**Test status:** backend `uv run pytest` → 71 passed (DB-free + `@pytest.mark.db`,
Postgres must be up for the latter). Frontend `npm run test` → 23 passed. Both `tsc
--noEmit`, `eslint`, and `next build` are clean as of this handover.

## Pending work

In priority order:

1. **Real multi-turn conversation context** — not started. `ChatWorkspace` displays
   conversation history client-side, but the backend does **not** use prior exchanges
   as generation context today — every follow-up question is answered independently.
   This is the largest remaining item: touches `app/routers/query.py`,
   `app/schemas/query.py` (`QueryRequest`), and likely
   `app/services/generation/synthesizer.py`. No design has been started yet — needs a
   decision on how much history to thread through, how that interacts with the
   token-budget-based context meter (item 6 above), and how it behaves in the offline
   fallback path.
2. **Auth0 login — live browser verification not confirmed.** The backend-side gate is
   fully implemented and unit-tested (fail-open behavior is the load-bearing
   guarantee, see `specs/003-auth0-access-tier/quickstart.md` §4/§6). What's *not*
   confirmed is an actual successful login → `full_ai` answer_mode round-trip in a real
   browser against a real Auth0 tenant. If it doesn't work, the first thing to check is
   the Auth0 Application's type in the dashboard — it must be **Single Page
   Application**, not Regular Web App or Machine-to-Machine (SPA is required for the
   PKCE flow `@auth0/auth0-react` uses).
3. **`docs/auth0-creds.txt` / `docs/auth0-users.txt` cleanup** — see Prerequisites
   below. These are local-only, untracked, and were **not** committed or pushed. Delete
   them once you've transferred whatever Auth0 tenant access you need through a proper
   secrets channel (Slack DM, password manager — not git).
4. Everything under "MVP-real vs Phase-2-stub line" in `CLAUDE.md` is **deliberately**
   unbuilt per the project constitution — GROBID ingestion, SPECTER2, cross-encoder
   rerank, real NLI citation-grounding, ragas/langfuse eval, Celery/RQ workers, the MCP
   client. Don't treat these as bugs; they raise `NotImplementedError` pointing at the
   relevant `STRATEGY.md` section on purpose (Constitution Principle IV — loud stubs,
   never silent no-ops).

## Prerequisites

- **Docker Desktop** — for Postgres/pgvector (GROBID is compose-profile-gated, not
  needed for MVP).
- **uv** (Python package/venv manager) — backend pins Python 3.12 explicitly
  (`uv python install 3.12` if needed).
- **Node.js** + npm — for the frontend.
- **Azure OpenAI resource** (optional) — one resource, two deployments (chat +
  embeddings). Leave unset to run fully offline; see `src/backend/.env.example`.
- **Auth0 tenant** (optional, only needed to exercise the "permitted" access-gate
  path) — full one-time setup steps are in
  `specs/003-auth0-access-tier/quickstart.md` §1: create an API with RBAC + a
  permission (e.g. `access:llm`), assign it to a test user via a role, and create a
  **Single Page Application** for frontend login. None of this is required to run or
  demo the app — the whole point of the gate design is that it degrades gracefully
  with zero Auth0 config.

### Environment variables

Copy `src/backend/.env.example` → `src/backend/.env` and
`src/frontend/.env.example` → `src/frontend/.env.local`, then fill in only what you
need:

**Backend** (`src/backend/.env`): `DATABASE_URL` is the only required one (default
value already points at the docker-compose Postgres). Everything else —
`AZURE_OPENAI_*`, `AUTH0_*`, `MCP_SERVER_URL` — is optional and offline-safe when unset.

**Frontend** (`src/frontend/.env.local`): `NEXT_PUBLIC_API_URL` (defaults to
`http://localhost:8000` if unset). `NEXT_PUBLIC_AUTH0_DOMAIN` /
`NEXT_PUBLIC_AUTH0_CLIENT_ID` / `NEXT_PUBLIC_AUTH0_AUDIENCE` only if exercising the
Auth0 login path.

No real secrets are committed anywhere in this repo — `.env`/`.env.local` are
gitignored, and `docs/auth0-creds.txt`/`docs/auth0-users.txt` (this machine's actual
Auth0 tenant credentials, used for local testing) were deliberately left untracked and
excluded from this handover commit.

## Known gotchas

- **`guardrails-ai` was dropped** from backend deps — its transitive install didn't
  complete in this dev environment. `schema_guardrail.py` enforces the response schema
  with plain Pydantic instead. Worth re-attempting if you need it and the install story
  has improved.
- **Windows/PowerShell + Unicode**: `Get-Content -Raw`/`Set-Content` without explicit
  `-Encoding utf8` silently corrupts non-ASCII characters (em-dashes specifically). Use
  the Read/Write/Edit-tool equivalent (or `-Encoding utf8` explicitly) for any file with
  non-ASCII text — never plain PowerShell text substitution.
- A single dev backend process can be left running on port 8000 across sessions (from
  `run_app.bat` or a manual `uvicorn` run) — if a fresh backend start fails with
  `WinError 10048` (port already in use), that's why; find and stop the stale process
  before assuming your code changes aren't taking effect.

## Before you push further changes

This handover commit includes **all** work completed since the initial scaffold commit
(`aac67d1`) — specs 002/003 in full, the frontend redesign, the theme, and the context
meter. Nothing was cherry-picked or left out except the two Auth0 credential files
above. Going forward, prefer small, focused commits rather than letting work
accumulate uncommitted like this did.
