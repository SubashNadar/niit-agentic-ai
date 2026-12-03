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
   gate, not an access-control gate — unpermitted users degrade to the offline fallback
   answer, never an error or broken request (Constitution Principle VII, "fails open in
   both directions"). Backend verifies Auth0 JWTs (RS256/JWKS, no client secret needed).
   **28/28 tasks done**. The frontend now starts on a cinematic Auth0 login page and
   redirects successful login to `/ask`; `/ask`, `/papers`, and `/papers/[paperId]` are
   protected by `AuthGate`. The backend premium branch was verified locally with
   Azure OpenAI configured and `answer_mode: "full_ai"` returned successfully.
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
7. **Real multi-turn conversation context** — follow-up questions now send recent
   conversation history from the frontend to the backend. The backend builds a
   contextual query for routing, retrieval, generation, and context-token estimation,
   including the offline fallback path.
8. **Second-stage retrieval reranking slot** — RRF candidates now pass through an
   optional model-backed reranker before relevance-floor filtering. When
   `RERANKER_PROVIDER=cohere` and `RERANKER_API_KEY` are configured it calls Cohere's
   rerank API; otherwise, or if the provider fails, it falls back to an offline
   deterministic scorer that boosts exact query-token, phrase, number, and table
   matches.
9. **Real NLI citation-grounding** — the citation-grounding guardrail
   (`app/services/guardrails/citation_grounding.py`, STRATEGY.md §5.7) now runs a real
   LLM-judge entailment check ("does this source text support this claim?") in one
   batched call to the existing Azure OpenAI chat deployment whenever
   `settings.has_azure_openai` — no new API key or dependency needed. Any missing config,
   timeout, or malformed judge response falls back to the original MVP token-overlap
   check rather than skipping verification, per constitution.md Principle II ("never
   bypassed for latency"). `run_post_generation_guardrails`/`verify_citations` now take
   the request's (possibly access-tier-scoped) `Settings`, so unpermitted users
   automatically get the offline overlap check same as the rest of the fallback path.
   Covered by `tests/backend/test_guardrails_citation_grounding.py`.
10. **Performance evaluation harness** — `app/eval/` (README "Performance Evaluation"
    deliverable / STRATEGY.md §7). A custom, dependency-light harness rather than
    ragas/langfuse themselves (documented rationale in `app/eval/__init__.py` — same
    reasoning as the `guardrails-ai` swap below), scoring: routing accuracy (14 labeled
    cases against the real router), SQL-route answer correctness (8 cases), retrieval
    top-1 accuracy + mean reciprocal rank (6 cases, phrased against near-unique abstract
    vocabulary so the metric is discriminating with only one chunk seeded per paper), and
    catch-rate/false-positive-rate for all three claim-level guardrails. Run as a
    human-readable report via `uv run python scripts/run_eval.py` (`--out` writes JSON),
    or as regression-gated tests: `tests/backend/test_eval_harness.py` (DB-free) and
    `tests/backend/integration/test_eval_harness_e2e.py` (`@pytest.mark.db`). Currently
    scores 100% on every metric against the seeded corpus. Not yet covered: latency SLOs
    and an LLM-judge score for free-text cross-paper reasoning quality — see
    `GAP_ANALYSIS.md`. Building this also surfaced a real, unrelated bug: `resolve_sql_answer`
    (`app/services/retrieval/sql_retriever.py`) has an unreachable "how many papers cite
    `<title>`" branch, shadowed by an earlier unanchored `"how many papers" in q` check —
    not fixed as part of this item, tracked in `GAP_ANALYSIS.md` instead.
11. **Relevance-floor fix — off-topic questions no longer get a confidently wrong answer**
    (found live during a demo). RRF fusion and the reranker both min-max normalize scores
    so the *best available* candidate is always ~1.0 relative to the rest of a small
    candidate set — with only one uploaded paper's chunks in scope, a totally unrelated
    question ("What's the weather today?") scored a perfect "100% match" against a
    FlashAttention chunk and got a confident, wrong offline-stub answer instead of a
    clarify/no-relevant-content response. `apply_relevance_floor`/`filter_relevant_chunks`
    (`app/services/guardrails/relevance_floor.py`) now also require a minimum *absolute*
    query/content token-overlap ratio, independent of the relative RRF/rerank score — a
    chunk that shares essentially no vocabulary with the query is dropped even if it's the
    top-ranked (only) candidate available. **First pass of this fix had its own bug**,
    caught by the same live demo immediately after: the overlap check didn't filter
    stopwords, so "what is weather today" shared the word "is" with ordinary chunk
    prose (any real paragraph has "is"/"a"/"the" constantly) and slipped through anyway.
    Fixed by excluding a stopword list and requiring token length > 2 on both sides of
    the comparison, mirroring the existing pattern in `llm_client.py`'s stub-context
    picker. Covered by `tests/backend/test_guardrails_relevance_floor.py` (including the
    literal reported query); the eval harness's retrieval cases still score 100% top-1/MRR
    after this change (one previously-passing-through
    off-topic chunk now correctly excluded from a couple of cases).
12. **Confidence-score bug fix — every RAG/HYBRID answer was silently capped at 75%**
    (found while verifying item 11 above: the "no relevant content" response for an
    off-topic query showed `final confidence 75%` even with zero guardrail-worthy
    problems, which didn't add up). Root cause:
    `run_post_generation_guardrails`'s schema-guardrail check
    (`app/services/guardrails/pipeline.py`) built a candidate response dict missing the
    required `answer_mode` field (`QueryResponse` has no default for it), so
    `validate_response_schema` failed on *every single call* regardless of answer
    quality — a constant, invisible -0.25 penalty applied to every RAG/HYBRID
    `final_confidence` in the entire app, present since this guardrail was first built.
    No test caught it because nothing asserted an actual `final_confidence` value from a
    real pipeline run. Fixed by adding the missing placeholder field (same pattern as
    the existing `"confidence": 1.0` placeholder already in that dict — this function
    only checks response *shape*, not real values). New coverage:
    `tests/backend/test_guardrails_pipeline.py`.
13. **GROBID structural PDF parsing wired into the upload pipeline** (2026-09-04, was the
    top scoped-and-unblocked item in `GAP_ANALYSIS.md`'s checklist). `grobid_client.py`
    is no longer a stub: it POSTs to a running GROBID instance's
    `/api/processFulltextDocument` and parses the TEI response into STRATEGY.md §1's
    unified document schema (title, authors/affiliations, venue, year, abstract, an
    ordered section tree, and a raw parsed bibliography). `upload_pipeline.py` tries this
    first whenever `settings.has_grobid` (new `GROBID_URL`/`GROBID_TIMEOUT_SECONDS`
    settings, optional/offline-safe like every other integration in this app); any
    failure (unconfigured, unreachable, malformed TEI, or a document GROBID couldn't
    usefully parse) falls back to the existing PyMuPDF/pdfplumber path unconditionally —
    same model-then-offline-fallback shape as `reranker.rerank_chunks`. A real GROBID
    success now gives an upload genuine `section_title`/`section_type`-tagged chunks
    (`chunk_grobid_document` in `chunking.py`) instead of the flat fallback path's
    untitled paragraph windows, plus populates `Paper.title/abstract/publication_venue/
    publication_year` and creates/links `Author`/`PaperAuthor` rows — all best-effort
    (wrapped so a metadata-application failure never fails an upload whose content
    already parsed). Table extraction (pdfplumber) is unchanged and always runs
    independently of which text path was used, since GROBID doesn't extract table data
    either way. `docker-compose.yml`'s existing `ingestion`-profile `grobid` service is
    unchanged; the backend now also forwards `GROBID_URL` to it, but it's still not
    started or reachable by default — nothing changes for anyone who hasn't opted in.
    Not built here (still Phase 2, as documented in `grobid_client.py`): equations
    (Nougat), and persisting the parsed bibliography into a `Citation`/entity-resolved
    graph for the papers a given upload *cites* — the `references` field is parsed and
    returned but nothing downstream consumes it yet.
    New coverage: `tests/backend/test_grobid_client.py` (DB-free TEI parsing + HTTP
    wrapper), `tests/backend/test_chunking_grobid.py` (DB-free section-tagged chunking),
    `tests/backend/integration/test_upload_pipeline_grobid.py` (`@pytest.mark.db`:
    GROBID-success, GROBID-failure-falls-back, and GROBID-unconfigured-skips-straight-
    to-fallback, calling `process_upload` directly against a real DB). Full suite: 120
    passed. Not verified against a real running GROBID container (the `lfoppiano/grobid`
    image is several GB and wasn't pulled in this environment) — all three code paths
    are covered by monkeypatching `parse_pdf_via_grobid` at the boundary instead; the TEI
    parsing itself is tested against a realistic synthetic TEI document.
14. **MCP client — real external academic API integration** (2026-09-05, was the top
    remaining item in `GAP_ANALYSIS.md`'s checklist). `mcp_client.py` is no longer a
    stub: `call_mcp_tool(tool_name, arguments, settings)` calls Semantic Scholar's public
    Graph API (`lookup_paper`, `get_citation_graph`) — a direct REST integration rather
    than a real MCP-protocol server, since none is deployed anywhere in this repo's
    infra (STRATEGY.md §7's other named MCP use case, escalation notification, was
    already built separately as a plain Slack webhook, see item 13's sibling in
    `notifications.py`). The offline-safe public entry point,
    `fetch_external_paper_metadata(paper, settings)`, returns `None` — never raises —
    when `MCP_SERVER_URL` is unset, the paper has neither a DOI nor an arXiv ID, or every
    identifier lookup fails (network, timeout, rate limit, malformed response, or a 404);
    same dual-path shape as the reranker/citation-grounding/GROBID integrations. New
    `Settings` fields: `mcp_server_url` (repurposes the previously-unused Phase-2
    placeholder), `mcp_api_key` (optional — raises Semantic Scholar's unauthenticated
    rate limit, not required), `mcp_timeout_seconds`. Wired into
    `GET /api/v1/papers/{paper_id}` as an optional `external_metadata` field
    (`semantic_scholar_id`, `citation_count`, `reference_count`, `url`) — omitted
    entirely, not null-filled, when unavailable; not wired into the papers *list*
    endpoint (would mean one external call per row per page) or into
    ingestion/escalations.
    Live testing against the real API (not just mocks) surfaced and fixed two real bugs
    before this shipped: (1) this repo's seeded corpus pairs every paper with a synthetic
    placeholder DOI (`10.5555/nips2017.7181` etc.) alongside a genuinely real arXiv ID —
    a DOI-only lookup would 404 on the entire seeded corpus, so
    `fetch_external_paper_metadata` now tries DOI then arXiv (`_external_ids`), not just
    the first identifier present; (2) `arxiv_id` is stored pre-prefixed in that same seed
    data (`"arXiv:1706.03762"`, not `"1706.03762"`), which would have produced a broken
    double-prefixed `"ARXIV:arXiv:1706.03762"` — now stripped before use. New coverage:
    `tests/backend/test_mcp_client.py` (11 DB-free cases, mocked httpx — including
    regression tests for both bugs above) and two additions to
    `tests/backend/integration/test_papers_sql_routes.py` (`@pytest.mark.db`: omitted by
    default when unconfigured; present when the fetch is monkeypatched). Full suite: 133
    passed, ruff clean. A direct call for arXiv:1706.03762 ("Attention Is All You Need")
    returned its real Semantic Scholar ID and citation count before this sandbox's shared
    IP hit Semantic Scholar's unauthenticated rate limit on subsequent calls; that
    rate-limited case was also observed live and confirmed the fallback degrades to
    `None` without raising, exactly as designed.
15. **Eval harness extended: latency SLOs + cross-paper reasoning quality**
    (2026-09-05, closed the eval harness's last named gap from item 10 above). Two new
    scorers in `app/eval/harness.py`: `evaluate_latency` times the real
    `/api/v1/query` endpoint per route family (SQL/RAG/HYBRID) against STRATEGY.md
    §6's stated 3–8s pipeline budget; `evaluate_cross_paper_reasoning` is the one
    metric needing a real generation call plus a real LLM-judge call, not a
    deterministic check — each case names 2 source-paper-specific facts a good answer
    must engage with, and a case only "passes" at full rubric coverage. Every
    cross-paper case is skipped (not failed) when the response wasn't a genuine
    `full_ai` answer or the judge call fails, with a `skip_reason` distinguishing the
    two. `scripts/run_eval.py` now overrides the AI-permission dependency to `True`
    when Azure OpenAI is configured, since this repo's own dev environment has *both*
    Azure and Auth0 configured and an unauthenticated eval run would otherwise always
    hit the offline fallback via the unrelated cost-control gate — this also fixes the
    same latent gap for the pre-existing SQL/retrieval scorers.
    **Two real bugs found and fixed via live testing against this environment's actual
    Azure deployment:** the new judge call initially copied `citation_grounding.py`'s
    `temperature=0`, which this environment's chat deployment (a newer reasoning-style
    model) rejects outright with a 400 `unsupported_value` error — every real judge
    call was failing silently, always reporting "skipped." Investigating that surfaced
    the *same* bug already present in `citation_grounding.py` itself: its real
    LLM-judge path has apparently been silently falling back to the offline
    token-overlap check on every real call in this environment, never actually
    exercising "the most important guardrail"'s real path despite Azure being
    configured. Both fixed by dropping the `temperature` override entirely (verified
    both now return real judgments against the live API).
    Tests: `tests/backend/test_eval_harness.py` (new DB-free cases for both scorers,
    including monkeypatched judge-success/judge-failure paths) and two additions to
    `tests/backend/integration/test_eval_harness_e2e.py` (`@pytest.mark.db`: real
    latency against the seeded corpus; deterministic "always skipped via a plain
    unauthenticated TestClient" for cross-paper reasoning). Full suite: 140 passed,
    ruff clean. Verified end-to-end via `scripts/run_eval.py` against the live API:
    latency genuinely breached the SLO once (9.39s on a real RAG generation call — a
    real finding, left as-is, not a bug); cross-paper reasoning correctly scored one
    case at 100% coverage and one at 50% (the model honestly reported that
    FlashAttention's specific memory technique isn't described in its seeded abstract
    chunk — also a real finding about the seeded corpus's abstract-only depth, not a
    bug in the harness).

## Problem statement coverage

This maps the external README problem statement to the current repo state.

| README requirement | Current status |
|---|---|
| Academic PDF ingestion | **Done for MVP** — user uploads are parsed by GROBID first when configured (real title/authors/venue/year/section-tree extraction), falling back to PyMuPDF plus pdfplumber table fallback otherwise; chunked, embedded, stored, and session-scoped either way. Equation/figure-structured parsing (Nougat) remains Phase 2. |
| Natural-language research interface | **Done** — Next.js `/ask` experience supports conversational questions, streaming answers, session history, uploaded-paper selection, and visible pipeline trace. |
| Intelligent RAG / SQL / Hybrid routing | **Done for MVP** — heuristic and classifier-assisted routing supports RAG, SQL, HYBRID, and CLARIFY with confidence gates and query logs. |
| Structured metadata database | **Done for MVP** — PostgreSQL stores papers, metadata, chunks, query logs, and escalations; SQL retrieval supports metadata-style questions. |
| Vector search with pgvector | **Done** — dense chunk embeddings are stored in pgvector and used by retrieval. Offline deterministic embeddings keep the app runnable without API keys. |
| Hybrid retrieval | **Done for MVP + Phase-2 slice** — SQL can constrain candidate papers and RAG retrieval answers from those candidates; fused candidates are reranked before generation with optional model-backed reranking. |
| Citation transparency and source traceability | **Done for MVP** — answers include source cards, citations, guardrail checks, confidence, and SSE pipeline events. Real NLI entailment verification remains Phase 2. |
| Guardrails against hallucinated citations | **Done for MVP** — schema, hallucinated-source, numeric-fidelity, relevance-floor, and citation-grounding checks are implemented and tested. Full NLI citation judging remains Phase 2. |
| Human expert review / handoff | **Done for MVP** — escalation model/API exists for low-confidence or guardrail-failure handoff context. Rich reviewer workflow remains Phase 2. |
| Performance evaluation | **Done (2026-09-05)** — custom eval harness (`app/eval/`) scores routing accuracy, SQL-answer correctness, retrieval accuracy, guardrail effectiveness, per-request latency against a documented SLO, and LLM-judged cross-paper reasoning quality against the seeded corpus, in addition to the unit/integration tests covering routing, retrieval, guardrails, upload flow, streaming contracts, auth, and frontend behavior. See item 15 above. Formal ragas/langfuse dashboards were deliberately not adopted (dependency-weight tradeoff, documented in `app/eval/__init__.py`). |
| External academic API integration via MCP | **Done (2026-09-05)** — `mcp_client.py` calls the real Semantic Scholar Graph API for citation-graph lookups (not a real MCP-protocol server, see item 14 above), wired into `GET /api/v1/papers/{paper_id}`'s optional `external_metadata` field, offline-safe when unconfigured or on failure. |
| Authenticated premium/full-AI path | **Done** — Auth0 login, protected app routes, token forwarding, backend JWT verification, fail-open fallback, and Azure-backed `answer_mode: "full_ai"` verification are complete. |
| Documentation | **Done for MVP** — architecture strategy, specs, quickstarts, project flow, handover, API contracts, and setup notes exist. |

**Test status:** backend `uv run pytest ../../tests/backend` → 140 passed
(`@pytest.mark.db` included; Postgres must be up). Backend `ruff` is clean. Frontend
`npm run lint`, `npx tsc --noEmit`, `npm run test` → 24 passed, and
`npx next build --webpack` are clean as of this handover. Plain `npm run build`
currently hits a local Next/Turbopack internal port-bind panic; the Webpack production
build passes.

## Pending work

The README's MVP-level requirements are covered. Remaining work is the advanced
production layer:

1. Everything still under "MVP-real vs Phase-2-stub line" in `CLAUDE.md` is
   **deliberately** unbuilt per the project constitution — SPECTER2, ragas/langfuse
   eval, Celery/RQ workers. Don't treat these as bugs; they raise `NotImplementedError`
   pointing at the relevant `STRATEGY.md` section on purpose (Constitution Principle IV
   — loud stubs, never silent no-ops). The reranker path is now implemented with
   optional Cohere support and offline fallback; swapping to a self-hosted
   `bge-reranker` remains optional hardening, not a missing pipeline stage.
   Citation-grounding is likewise now implemented with a real Azure OpenAI LLM-judge
   entailment check and offline fallback (see "Completed work" #9 above) — swapping to a
   dedicated NLI model remains optional hardening, not a missing guardrail. The MCP
   client (#14 above) is no longer in this bucket — it's a real, wired integration now.
2. Optional production hardening after Phase 2: richer reviewer UI for expert handoff,
   larger benchmark datasets, cloud paper storage, and deployment observability.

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
gitignored, tracked examples use placeholders, and a final scan found no
`docs/auth0-creds.txt` or `docs/auth0-users.txt` files in the repo.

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
