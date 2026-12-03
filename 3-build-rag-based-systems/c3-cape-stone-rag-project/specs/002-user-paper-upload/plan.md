# Implementation Plan: User-Uploaded Paper Ingestion & Scoped Query

**Branch**: `002-user-paper-upload` | **Date**: 2026-09-02 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-user-paper-upload/spec.md`

## Summary

Let a user upload their own PDF(s) through the frontend and query them in isolation from
the shared seeded corpus and from every other browser session. Real PDF text/table
extraction (PyMuPDF + pdfplumber) and flat paragraph-window chunking replace two of the
`app/services/ingestion/*` `NotImplementedError` stubs for this path only; GROBID stays
untouched/unwired. Uploaded papers are rows in the existing `papers` table
(`owner_session_id`/`upload_status`/`status_detail`/`expires_at` columns, one migration),
so the entire existing routing/hybrid-retrieval/guardrail/streaming pipeline reuses
unchanged — the only new cross-cutting mechanism is a mandatory session-isolation filter
baked into the retrieval functions (Constitution Principle VI, added by this feature).
This is a deliberate, documented constitution amendment (v1.0.0 → v1.1.0), not a silent
scope change — see `.specify/memory/constitution.md`'s amendment history and
`research.md` for the full rationale on every non-obvious choice below.

## Technical Context

**Language/Version**: Python 3.12 (backend, unchanged), TypeScript/Node 20+ (frontend,
unchanged)

**Primary Dependencies**: **New**: `pymupdf` (page text extraction), `pdfplumber` (table
extraction) — added to `src/backend/pyproject.toml`, now permitted per constitution
v1.1.0. Everything else unchanged (FastAPI, SQLAlchemy 2.0, Alembic, pgvector, the
existing Azure OpenAI embedding client). No GROBID, no Celery/RQ, no OCR library
(scanned-PDF failures are a clean error path, not OCR'd — confirmed with the user).

**Storage**: Same PostgreSQL 16 + pgvector instance. One new Alembic migration
(`0004_paper_upload_scoping`) adds four nullable columns to `papers` — see
`data-model.md`. No new tables, no `chunks` schema change.

**Testing**: pytest, extending the existing DB-free/`@pytest.mark.db` split — DB-free
unit tests for the new parsing/chunking functions against small synthetic PDF fixtures;
`@pytest.mark.db` integration tests for upload → ready → query, and critically for the
cross-session isolation guarantee (`quickstart.md` step 6).

**Target Platform**: Unchanged — Render (backend Docker), Vercel (frontend).

**Project Type**: Web application (unchanged split).

**Performance Goals**: Upload endpoint responds `202` within ~1–2s regardless of file
size (parsing happens in a `BackgroundTasks` job, not the request); a typical (<20-page)
uploaded PDF reaches `upload_status="ready"` within SC-001's 2-minute budget.

**Constraints**: No new infrastructure dependency — background processing uses FastAPI's
built-in `BackgroundTasks` (constitution v1.1.0 scope-constraint addition), not
Celery/RQ. Session isolation (Principle VI) must be structural — a required function
parameter compiled into the SQL `WHERE` clause, never an optional flag. Offline-safe
embedding fallback (existing `embed_text`) applies unchanged to uploaded chunks — the
feature works end-to-end with zero API keys, same as the rest of the app.

**Scale/Scope**: Bounded by FR-014 (≤20MB/file, ≤10 files/session) and FR-015 (24h
auto-expiry) — sized for individual papers in a single research session, not bulk corpus
import.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against `.specify/memory/constitution.md` **v1.1.0** (this feature's own
amendment — see amendment history in that file). Pre-amendment (v1.0.0), Principle IV and
the dependency-boundary constraint would have made this entire feature a hard violation;
the amendment is what makes the table below PASS rather than FAIL.

| Gate | Status | Note |
|---|---|---|
| I. Hybrid retrieval always dense+sparse+RRF | PASS | Uploaded-paper chunks flow through the same `vector_search_chunks`/`keyword_search_chunks`/`reciprocal_rank_fusion` functions as seeded chunks — no separate, single-mode retrieval path is introduced. |
| II. Citation-grounding guardrail never bypassed | PASS | Query responses sourced from uploaded papers go through the same `run_post_generation_guardrails` pipeline, unconditionally — no bypass branch for uploaded content. |
| III. Structured response contract | PASS | `{answer, citations[], confidence, route_used, sources[]}` is unchanged (`data-model.md`'s "changed contract" section); the only addition is an optional request header, not a response field. |
| IV. Phase-2 stubs are loud | PASS (amended) | `pdf_fallback.py`/`chunking.py` graduate to real, wired implementations for this path per the v1.1.0 amendment text; `grobid_client.py` remains an untouched, unwired `NotImplementedError` stub. SPECTER2, cross-encoder rerank, MCP client, ragas/langfuse, Celery/RQ are untouched. |
| V. Confidence gates | PASS | Routing's confidence gate and the guardrail pipeline's escalation trigger are not modified or bypassed for the upload path — an uploaded-paper query that's low-confidence still gets `CLARIFY`/escalation like any other. |
| VI. Session-scoped content isolation is structural *(new)* | PASS by construction | `owner_session_id` is a required parameter on every retrieval function touching `Chunk`/`Paper`, not optional — see `data-model.md`'s "Retrieval function signature changes" and `research.md` item 5. Verified by a dedicated `@pytest.mark.db` integration test (`quickstart.md` step 6). |

No unresolved violations. No Complexity Tracking entries needed — the one real
constitutional friction (forbidden dependencies + unwired-stub rule) was resolved via a
documented amendment, which is the process the constitution's own Governance section
prescribes for a genuine scope change, rather than an exception squeezed past the gate.

## Project Structure

### Documentation (this feature)

```text
specs/002-user-paper-upload/
├── plan.md                    # This file
├── research.md                # Phase 0 output: 7 resolved decisions
├── data-model.md               # Phase 1 output: Paper columns, Chunk reuse, retrieval signature changes
├── contracts/uploads-api.md    # Phase 1 output: new /api/v1/uploads contract + changed query header
├── quickstart.md               # Phase 1 output: upload → query → isolation-check → delete walkthrough
└── tasks.md                    # Phase 2 output (/speckit-tasks — not created by this command)
```

### Source Code (repository root)

```text
src/backend/app/
  db/models/paper.py                       # + owner_session_id, upload_status, status_detail, expires_at
  alembic/versions/0004_paper_upload_scoping.py   # new migration
  schemas/upload.py                        # new: UploadAccepted, UploadListItem, UploadListResponse
  routers/uploads.py                       # new: POST/GET /api/v1/uploads, DELETE /api/v1/uploads/{id}
  routers/query.py                         # + X-Session-Id header threaded into retrieval calls
  dependencies.py                          # + SessionId header dependency
  services/ingestion/
    pdf_fallback.py                        # stub body replaced: real PyMuPDF text + pdfplumber table extraction
    chunking.py                            # stub body replaced: real flat paragraph-window chunking (TEXT/TABLE)
    grobid_client.py                       # UNCHANGED — still a loud NotImplementedError stub
    upload_pipeline.py                     # new: orchestrates parse -> chunk -> embed -> persist -> status update, run via BackgroundTasks
  services/retrieval/
    vector_retriever.py                    # + required owner_session_id param, mandatory join filter
    sql_retriever.py                       # + required owner_session_id param on candidate_paper_ids / keyword_search_chunks

tests/backend/
  test_pdf_fallback.py                     # new, DB-free: text/table extraction against small synthetic fixtures
  test_chunking_upload.py                  # new, DB-free: paragraph-window chunking rules
  integration/test_uploads_flow.py         # new, @pytest.mark.db: upload -> ready -> query -> delete
  integration/test_upload_session_isolation.py   # new, @pytest.mark.db: the Principle VI guarantee

src/frontend/
  lib/api.ts                               # + uploadPaper, listUploads, deleteUpload; session-id header on postQuery/postQueryStream
  lib/session.ts                           # new: get-or-create X-Session-Id in localStorage
  components/ChatWorkspace.tsx             # + wire real uploadPaper()/session-id instead of the honest always-fails stub
  components/SessionRail.tsx               # + real UploadItem data (status/expiry) from listUploads() instead of client-only state

tests/frontend/
  components/ChatWorkspace.test.tsx        # + real upload flow assertions (mocked fetch), replacing the "always fails" case
```

**Amendment (2026-09-03)**: This plan predates `ChatWorkspace.tsx` (a later, separately-scoped
frontend redesign — conversation thread + session rail + context handover — that replaced the
single-shot `QueryChat.tsx` this plan originally referenced). That redesign already built the
upload UI this feature needs: a file-picker button in the ask bar and a "Your papers" list in
`SessionRail.tsx`, deliberately left wired to an honest "not implemented yet" stub pending this
backend. There is no `UploadPanel.tsx` to build — this feature's frontend work is now wiring
that existing, already-designed UI to the real endpoints below, not building new UI from
scratch.

**Structure Decision**: Extends the existing web-application split (`src/backend` +
`src/frontend`) in place — no new top-level project, no new service. Backend changes are
additive (new router, new columns, two stub bodies filled in, two existing retrieval
functions gain a required parameter); frontend changes replace the honest stub in
`ChatWorkspace.tsx`/`SessionRail.tsx` with real API calls, plus one new small session-id
helper (`lib/session.ts`).

## Complexity Tracking

*No constitution violations remain after the v1.1.0 amendment above — table intentionally
empty.*
