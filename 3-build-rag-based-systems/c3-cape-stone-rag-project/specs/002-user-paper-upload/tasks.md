---

description: "Task list for specs/002-user-paper-upload"
---

# Tasks: User-Uploaded Paper Ingestion & Scoped Query

**Input**: Design documents from `specs/002-user-paper-upload/` (plan.md, spec.md,
research.md, data-model.md, contracts/uploads-api.md, quickstart.md)

**Tests**: Included — Constitution Principle VI (session isolation is structural, not
optional) is a privacy guarantee that's only actually verified by a test, and
`quickstart.md` calls the isolation check "the one integration test that must exist and
pass before this feature is considered done."

**Organization**: Tasks are grouped by user story (spec.md: US1/US2 both P1, US3 P2).
**Frontend note**: the plan predates `ChatWorkspace.tsx` (`components/ChatWorkspace.tsx`,
`components/SessionRail.tsx`), a later redesign that already built this feature's upload
UI — a file-picker button and a "Your papers" list — deliberately wired to an honest
"not implemented yet" stub. There is no `UploadPanel.tsx` to build; frontend tasks here
wire that existing UI to the real endpoints below.

## Phase 1: Setup

- [ ] T001 Add `pymupdf` and `pdfplumber` to `src/backend/pyproject.toml` dependencies, run `uv sync` (permitted per constitution v1.1.0, scoped to page text/table extraction only — not a GROBID replacement)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Schema, real ingestion modules, and the structural session-isolation filter every user story depends on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T002 Add `owner_session_id: str | None`, `upload_status: UploadStatus | None`, `status_detail: str | None`, `expires_at: datetime | None` columns (+ `UploadStatus` enum: processing/ready/failed) to `Paper` in `src/backend/app/db/models/paper.py` (data-model.md "Paper — new columns")
- [ ] T003 Create Alembic migration `src/backend/alembic/versions/0004_paper_upload_scoping.py` adding those four nullable columns, indexed on `owner_session_id` and `expires_at`; existing seeded rows get all four `NULL`
- [ ] T004 [P] Implement real PyMuPDF (`fitz`) per-page text extraction in `app/services/ingestion/pdf_fallback.py`'s `extract_text_and_images()` — replaces the `NotImplementedError` body (research.md item 1)
- [ ] T005 [P] Implement real pdfplumber table extraction in `app/services/ingestion/pdf_fallback.py`'s `extract_tables()` — replaces the `NotImplementedError` body; a scanned/no-text-layer PDF surfaces as a clean failure here, not OCR'd (research.md item 1, confirmed with user)
- [ ] T006 Implement real flat paragraph-window chunking in `app/services/ingestion/chunking.py`'s `chunk_document()` — one `TEXT` chunk per ~300–500 token paragraph window (15% overlap, never mid-sentence) plus one `TABLE` chunk per extracted table, `parent_chunk_id` stays null (research.md item 2)
- [ ] T007 Add required `owner_session_id: str | None` parameter to `vector_search_chunks()` in `app/services/retrieval/vector_retriever.py`; join `Chunk`→`Paper` and add the mandatory `(Paper.owner_session_id IS NULL OR == owner_session_id) AND (Paper.expires_at IS NULL OR > now())` filter before any `paper_ids` narrowing (data-model.md "Retrieval function signature changes", Constitution Principle VI)
- [ ] T008 Add the identical required `owner_session_id` parameter + join filter to `keyword_search_chunks()` and `candidate_paper_ids()` in `app/services/retrieval/sql_retriever.py`
- [ ] T009 Add a `SessionId = Annotated[str | None, Header(alias="X-Session-Id")]` dependency to `app/dependencies.py`
- [ ] T010 Update `app/routers/query.py`: accept `SessionId` on both `POST /api/v1/query` and `POST /api/v1/query/stream`, thread `owner_session_id` into every retrieval call
- [ ] T011 Update `app/services/streaming/stream_query.py`'s `stream_query()` to accept `owner_session_id: str | None` and thread it into the retrieval calls it makes directly

**Checkpoint**: Real parsing/chunking exist and are unit-testable; every retrieval function structurally requires a session-scoping decision. Nothing is wired into a live upload route yet.

---

## Phase 3: User Story 1 - Upload a paper and ask about it (Priority: P1)

**Goal**: A user uploads a PDF, it becomes queryable, and they get a cited answer drawn from it — including facts inside tables.

**Independent Test**: Upload a PDF containing a table, wait for `upload_status: "ready"`, ask a question whose answer is a value from that table, confirm the answer and citation are correct.

### Tests for User Story 1

- [ ] T012 [P] [US1] DB-free unit tests for `extract_text_and_images()`/`extract_tables()` against small synthetic PDF fixtures (including one with a table) in `tests/backend/test_pdf_fallback.py`
- [ ] T013 [P] [US1] DB-free unit tests for `chunk_document()`'s paragraph-window sizing/overlap rules in `tests/backend/test_chunking_upload.py`

### Implementation for User Story 1

- [ ] T014 [US1] Create `app/schemas/upload.py`: `UploadAccepted`, `UploadListItem`, `UploadListResponse` (contracts/uploads-api.md)
- [ ] T015 [US1] Create `app/services/ingestion/upload_pipeline.py`: orchestrates parse (T004/T005) → chunk (T006) → embed (existing `embed_text`, unchanged) → persist `Chunk` rows → flip `Paper.upload_status` to `ready` or `failed` with `status_detail`
- [ ] T016 [US1] Create `app/routers/uploads.py`: `POST /api/v1/uploads` (multipart `file`, requires `X-Session-Id`) — validates PDF content-type (415 otherwise), ≤20MB (413 otherwise), <10 non-expired uploads for this session (429 otherwise); inserts a `Paper` row (`upload_status="processing"`, `expires_at=now()+24h`); runs `upload_pipeline` via FastAPI `BackgroundTasks`; returns `202 UploadAccepted`
- [ ] T017 [US1] Mount the uploads router in `app/main.py`
- [ ] T018 [US1] Add `uploadPaper(file, sessionId)` to `src/frontend/lib/api.ts` (multipart `POST /api/v1/uploads`, `X-Session-Id` header)
- [ ] T019 [US1] Create `src/frontend/lib/session.ts`: get-or-create an opaque `X-Session-Id` in `localStorage`
- [ ] T020 [US1] Wire `ChatWorkspace.tsx`'s `handleFileChange` to call real `uploadPaper()` instead of the honest always-fails `setTimeout` stub; reflect the real `processing`/`ready`/`failed` status (poll `GET /api/v1/uploads`, T025) in the upload's rail entry
- [ ] T021 [US1] Thread the session id (from `lib/session.ts`) as `X-Session-Id` into `postQuery`/`postQueryStream` in `lib/api.ts`, passed from `ChatWorkspace.tsx`
- [ ] T022 [US1] Integration test (`@pytest.mark.db`): upload a PDF with a table → poll until `ready` → ask a question whose answer is in the table → citation references the uploaded `paper_id`, in `tests/backend/integration/test_uploads_flow.py`

**Checkpoint**: A user can upload a PDF and get a correct, cited answer from it, including from a table. `quickstart.md` steps 1–5 pass.

---

## Phase 4: User Story 2 - Uploaded papers stay private to the uploader (Priority: P1)

**Goal**: Session A's uploads are never visible, listable, retrievable, or citable from session B.

**Independent Test**: Upload under session A; from session B, query for content only in session A's paper and list session B's uploads — confirm zero leakage in either direction.

### Tests for User Story 2

- [ ] T023 [US2] Integration test (`@pytest.mark.db`): upload under session A, query the same question under session B → response never cites session A's `paper_id`, in `tests/backend/integration/test_upload_session_isolation.py`
- [ ] T024 [US2] Integration test, same file: `GET /api/v1/uploads` under session B returns `{"items": []}` while session A's upload exists and is `ready`

**Checkpoint**: The structural isolation filter from T007/T008 is proven end-to-end, not just by construction. This is the load-bearing test for the whole feature per `quickstart.md`.

---

## Phase 5: User Story 3 - See and manage what was uploaded (Priority: P2)

**Goal**: A user can see each upload's status and remove one they no longer want queryable.

**Independent Test**: Upload two PDFs, confirm both listed with correct status, remove one, confirm it's gone from the list and no longer queryable.

### Implementation for User Story 3

- [ ] T025 [US3] `GET /api/v1/uploads` in `app/routers/uploads.py`: list the requesting session's non-expired papers with `upload_status`/`status_detail`/`uploaded_at`/`expires_at`
- [ ] T026 [US3] `DELETE /api/v1/uploads/{paper_id}` in `app/routers/uploads.py`: `204` on success (cascade-deletes `Chunk` rows via the existing FK); identical `404` whether the paper doesn't exist, belongs to the shared corpus, or belongs to a different session (Principle VI — existence must not leak)
- [ ] T027 [US3] Add `listUploads(sessionId)` / `deleteUpload(paperId, sessionId)` to `src/frontend/lib/api.ts`
- [ ] T028 [US3] Wire real `listUploads()`/`deleteUpload()` into `SessionRail.tsx`'s "Your papers" section and its remove (×) button, replacing the client-only `UploadItem` state
- [ ] T029 [US3] Opportunistic expiry sweep (`DELETE FROM papers WHERE owner_session_id IS NOT NULL AND expires_at <= now()`) at the top of the `POST /api/v1/uploads` handler (research.md item 7 — read-time filtering already guarantees correctness; this just reclaims storage)

**Checkpoint**: All three user stories independently functional. `quickstart.md` step 7 passes.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T030 Update `tests/frontend/components/ChatWorkspace.test.tsx`'s upload test ("shows an uploaded file... not available") to mock the real `/api/v1/uploads` endpoint and assert the real `processing` → `ready` transition, replacing the stubbed-failure assertion
- [ ] T031 Run `uv run pytest` (full suite, DB-free + `@pytest.mark.db`), `uv run ruff check .`, frontend `tsc --noEmit`, `npx eslint .`, `npm run test`, `npm run build` — confirm zero regressions
- [ ] T032 Walk `quickstart.md` end-to-end manually (upload → query → isolation check → delete) against a running stack

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup. BLOCKS all user stories — real parsing/chunking and the structural session filter are shared by every story.
- **User Story 1 (Phase 3)**: Depends on Foundational only.
- **User Story 2 (Phase 4)**: Its tests depend on US1's upload endpoint existing (T016) to have something to isolate — can't prove isolation without an upload path — so T023/T024 depend on T016, not just Foundational.
- **User Story 3 (Phase 5)**: Depends on Foundational + T016 (needs `Paper` rows created by the upload endpoint to list/delete).
- **Polish (Phase 6)**: Depends on all desired stories being complete.

### Parallel Opportunities

- T004/T005 (PyMuPDF text, pdfplumber tables) in parallel — different functions, same file, but independent logic; coordinate on the file if working simultaneously.
- T012/T013 (US1 unit tests) in parallel with each other.
- Once T016 exists, US2's tests (T023/T024) and US3's implementation (T025–T029) can proceed in parallel — different concerns, same router file, so sequence router edits if working simultaneously.

---

## Implementation Strategy

### MVP First (User Story 1 + 2 together — both are P1)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (T007/T008's structural filter is the load-bearing piece, same category as Auth0's `resolve_ai_permission()` was for feature 003)
3. Complete Phase 3: User Story 1 (real ingestion + upload endpoint + frontend wiring)
4. Complete Phase 4: User Story 2 (isolation tests) immediately after — don't ship US1 without proving US2 holds
5. **STOP and VALIDATE**: run `quickstart.md` step 6 (the isolation check) before treating this as done
6. User Story 3 (Phase 5) is a management-UI layer on top — ships last

### Incremental Delivery

1. Setup + Foundational → real parsing/chunking exist, unit-tested in isolation, before any route exists.
2. User Story 1 → uploads become queryable end-to-end.
3. User Story 2 → the privacy guarantee is proven, not just structurally present.
4. User Story 3 → list/remove UI, lowest risk, ships last.

---

## Notes

- [P] tasks touch different files (or clearly separable logic) with no unfinished dependency between them.
- T007/T008 are the single most important tasks in this feature — the entire enforcement point for Constitution Principle VI. Keep the filter unconditional; never make it an optional parameter a caller could omit.
- Frontend work is *wiring*, not building from scratch — `ChatWorkspace.tsx`/`SessionRail.tsx` already have the UI; see the Organization note above.
