---

description: "Task list for specs/004-graphite-workspace-redesign"
---

# Tasks: Graphite Workspace Redesign

**Input**: Design documents from `specs/004-graphite-workspace-redesign/` (plan.md,
spec.md, research.md, data-model.md, contracts/, quickstart.md)

**Tests**: Included — this repo's convention (`CLAUDE.md`, constitution's "DB-free tests
always green" / "contract tests are load-bearing" rules) treats the SSE/response
contract and any ownership-isolation logic as load-bearing, and `quickstart.md` already
names specific test files for this feature.

**Organization**: Tasks are grouped by user story (spec.md: US1–US5, P1→P5). US2, US3,
US4, and US5 all touch `query.py`/`stream_query.py` additively (different call sites, not
overlapping lines) — see the Dependencies section for the resulting sequencing; this
mirrors how `specs/003-auth0-access-tier` handled its own shared-route-file tasks.

## Phase 1: Setup

- [X] T001 [P] Create `src/backend/app/db/models/skill.py`: `Skill` SQLAlchemy model per `data-model.md` (`skill_id`, `owner_id`, `name`, `instructions`, `enabled`, `created_at`, `updated_at`)
- [X] T002 [P] Create `src/backend/app/db/models/guard.py`: `Guard` SQLAlchemy model + `GuardBehavior` `StrEnum` (`refuse`/`warn`) per `data-model.md`
- [X] T003 Create Alembic migration `src/backend/alembic/versions/0006_skills_guards.py` creating the `skills` and `guards` tables from T001/T002
- [X] T004 [P] Add nullable `owner_id: Mapped[str | None]` column to `QueryLog` in `src/backend/app/db/models/query_log.py`
- [X] T005 Create Alembic migration `src/backend/alembic/versions/0007_query_log_ownership.py` adding the T004 column

**Checkpoint**: Schema exists in code and migrations; nothing wired into routes yet.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The authenticated-identity mechanism, contract fields, and pipeline wiring every later user story depends on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T006 Implement `CurrentUser` dependency in `src/backend/app/dependencies.py` (research.md #1, constitution Principle IX): verifies the `Authorization` header via the same `PyJWKClient`/RS256/audience/issuer checks as `resolve_ai_permission`, returns the token's `sub` claim as the owner id, and raises `HTTPException(401)` on every failure mode (missing header, malformed/expired/tampered token, wrong audience/issuer, JWKS unreachable, or `settings.has_auth0` is `False`) — the deliberate fail-**closed** inverse of `resolve_ai_permission`
- [X] T007 [P] Add `GuardrailResult`-based `guardrails: list[GuardrailResult] = []` field to `QueryResponse` in `src/backend/app/schemas/query.py` (contracts/query-response-extension.md, constitution Principle III amendment v1.4.0); add `skill_ids: list[str] = []` and `guard_ids: list[str] = []` fields to `QueryRequest` in the same file
- [X] T008 [P] Add `guardrails: list[GuardrailResult]` field to `DoneEvent` in `src/backend/app/services/streaming/events.py`
- [X] T009 Wire the existing `PipelineResult.results` (already computed by `run_post_generation_guardrails`, currently discarded) into `QueryResponse.guardrails` in `src/backend/app/routers/query.py` and into `DoneEvent.guardrails` in `src/backend/app/services/streaming/stream_query.py` — this alone makes the four built-in guardrails' outcomes visible to the frontend, with zero new Guard entities involved yet
- [X] T010 Update `tests/backend/test_sse_events_contract.py` to assert `guardrails` is present on the `done` event (the coordinated-update Principle III's amendment requires, mirroring the existing `answer_mode` assertion)
- [X] T011 [P] Unit tests for `CurrentUser` in `tests/backend/test_current_user.py`: valid token → returns `sub`; missing header, malformed/expired/tampered token, wrong audience/issuer, unreachable JWKS, and `AUTH0_DOMAIN`/`AUTH0_AUDIENCE` unset → each raises `HTTPException(401)`, never returns a value and never hangs

**Checkpoint**: `CurrentUser` exists and is independently unit-tested; response/event schemas carry the new fields; built-in guardrail results already reach the frontend. Nothing story-specific is wired yet.

---

## Phase 3: User Story 1 - Consistent workspace theme and navigation (Priority: P1) 🎯 MVP

**Goal**: Every screen uses one consistent dark theme and a persistent top-bar + sidebar
shell that switches between Documents/Chats/Settings without a full reload.

**Independent Test**: Log in, visit every existing page, confirm consistent
colors/typefaces/component styles and a working, always-present nav shell.

### Tests for User Story 1

- [X] T012 [P] [US1] Vitest: `AppShell` renders all nav items, marks the active section, and switching sections doesn't unmount the shell, in `tests/frontend/AppShell.test.tsx`

### Implementation for User Story 1

- [X] T013 [P] [US1] Replace the `:root` token block in `src/frontend/app/globals.css` with the Graphite palette (research.md #6): `--color-bg`, `--color-surface`, `--color-accent`, `--color-ink`, etc. remapped to the mockup's dark/orange values, removing every "Broadsheet" value; rebuild the shared `.btn`/`.badge`/card/list-row/chat-bubble/citation-superscript classes as Tailwind-utility combinations driven by the new tokens
- [X] T014 [US1] Swap the Google Fonts loaded via `next/font/google` in `src/frontend/app/layout.tsx` from the current three typefaces to Sora (display), IBM Plex Sans (body), and JetBrains Mono (data/mono)
- [X] T015 [US1] Create `src/frontend/components/AppShell.tsx`: top bar (brand mark, search-stub button, health pill polling `GET /health`, theme/typeface picker trigger, avatar) + left sidebar (Overview/Documents/Chats/Skills/Guards/Usage/Settings nav items, active-state highlighting, live counts next to Documents and Chats per FR-003) — replaces `components/AppHeader.tsx`'s role
- [X] T016 [US1] Wrap `src/frontend/app/ask/page.tsx`, `src/frontend/app/papers/page.tsx`, `src/frontend/app/papers/[paperId]/page.tsx`, and `src/frontend/app/escalations/page.tsx`/`[escalationId]/page.tsx` in the new `AppShell` from T015, removing their use of the old `AppHeader`
- [X] T017 [P] [US1] Delete or fold `src/frontend/components/AppHeader.tsx` into `AppShell.tsx` once T016 confirms nothing else references it
- [X] T018 [P] [US1] Restyle `src/frontend/components/LoginExperience.tsx` to the mockup's centered login-card + radial-glow pattern (same Auth0 `loginWithRedirect` action, new visual treatment, Graphite tokens only — no more hardcoded hex, continuing the fix already applied to this file)
- [X] T019 [US1] Create `src/frontend/app/overview/page.tsx` + `src/frontend/components/OverviewDashboard.tsx`: a landing page with stat cards for document count (from the existing `GET /api/v1/papers`) and the current browser's chat count (existing `ChatWorkspace` session-list state) — wrapped in `AppShell`; richer figures land in US5
- [X] T020 [P] [US1] Restyle the upload-status badges (`ready`/`processing`/`failed`) in `src/frontend/app/papers/page.tsx` (and wherever `UploadStatus` is rendered) using the new `.badge-ready`/`.badge-processing`/`.badge-failed` classes from T013
- [X] T021 Create `src/frontend/app/settings/page.tsx` (if it doesn't already exist as a route) with a theme/typeface picker per FR-016: persists the choice to `localStorage` and applies it immediately via a `data-theme`/`data-font` attribute the T013 tokens key off of

**Checkpoint**: The entire app is visually and navigationally consistent. Independently
shippable — no Skills/Guards/Usage/dock work is required for this to be complete.

---

## Phase 4: User Story 2 - Inspect an answer without leaving the conversation (Priority: P2)

**Goal**: Replace `ChatWorkspace`'s side-rail pipeline inspector with a resizable bottom
dev-tools dock (Sources/Retrieval/Context/Guards tabs), fed by data already available
today plus the new `guardrails` field from Foundational (T009).

**Independent Test**: Ask a question, open the dock, switch tabs, resize, collapse —
confirm Sources/Retrieval/Context match what the old side rail showed, and Guards shows
the four built-in guardrail results from T009.

### Tests for User Story 2

- [X] T022 [P] [US2] Vitest: `DevToolsDock` renders Sources/Retrieval/Context/Guards tabs, switches tabs, and resizes/collapses via drag and a collapse button, in `tests/frontend/DevToolsDock.test.tsx`

### Implementation for User Story 2

- [X] T023 [US2] Create `src/frontend/components/DevToolsDock.tsx`: resizable (drag top edge, per FR-006), collapsible bottom panel with Sources/Retrieval/Context/Guards tabs, mounted at the bottom of the chat column
- [X] T024 [US2] Move `src/frontend/components/PipelineInspector.tsx`'s Retrieval/Context rendering logic into `DevToolsDock`'s Retrieval and Context tab content (reusing the component, not rewriting its data logic) — remove its side-rail placement from `src/frontend/components/ChatWorkspace.tsx`
- [X] T025 [P] [US2] Add a Sources tab to `DevToolsDock` rendering the answer's `sources`/`citations` (reusing `src/frontend/components/SourceCard.tsx` and `src/frontend/components/CitationBadge.tsx` as-is)
- [X] T026 [P] [US2] Add a Guards tab to `DevToolsDock` rendering the new `QueryResponse.guardrails`/`DoneEvent.guardrails` array (name/passed/detail per entry) from Foundational T007–T009
- [X] T027 [US2] Update `src/frontend/components/ChatWorkspace.tsx` to mount `DevToolsDock` (T023) at the bottom of the chat column instead of the old side-rail inspector, wiring dock-open/collapsed state and which message is currently inspected
- [X] T028 [P] [US2] Update `src/frontend/lib/types.ts` (or equivalent shared response-type file) to add `guardrails` to the `QueryResponse`/`done`-event TypeScript types, matching T007/T008

**Checkpoint**: The chat screen's inspection UX is fully migrated to the dock, showing
real data including the (currently built-in-only) guardrails array.

---

## Phase 5: User Story 3 - Give the assistant a reusable instruction (Priority: P3)

**Goal**: Users can create named Skills and attach them to a chat so the attached
instructions are applied to generation in that chat.

**Independent Test**: Create a Skill, attach it to a chat, ask a question, confirm the
answer follows the instruction; detach/delete it and confirm subsequent answers don't.

### Tests for User Story 3

- [X] T029 [P] [US3] Unit tests for Skill CRUD ownership resolution (non-DB parts) in `tests/backend/test_skills_router.py`: unauthenticated request → `401`; malformed create payload → `422`
- [X] T030 [P] [US3] `@pytest.mark.db` integration tests in `tests/backend/test_skills_router.py`: create/list/edit/delete a Skill; a second user's token never sees or can modify the first user's Skill (404, not 403, per contracts/skills-guards-api.md)
- [X] T031 [P] [US3] Vitest: `SkillsPanel`/`SkillForm` create/edit/delete flow against a mocked API, in `tests/frontend/SkillsPanel.test.tsx`

### Implementation for User Story 3

- [X] T032 [P] [US3] Create `src/backend/app/schemas/skill.py`: `SkillCreate`, `SkillUpdate`, `SkillOut`, `SkillListResponse` per `contracts/skills-guards-api.md`
- [X] T033 [US3] Create `src/backend/app/routers/skills.py`: `GET/POST /api/v1/skills`, `PATCH/DELETE /api/v1/skills/{skill_id}`, all depending on `CurrentUser` (T006), filtering every query by `owner_id`
- [X] T034 [US3] Register the `skills` router in `src/backend/app/main.py`
- [X] T035 [US3] In `src/backend/app/routers/query.py` and `src/backend/app/services/streaming/stream_query.py`: resolve `QueryRequest.skill_ids` (T007) against the requesting user's own enabled Skills via `CurrentUser` (empty/ignored if no valid token or unknown/foreign/disabled id), and prepend their `instructions` into the generation system prompt in `src/backend/app/services/generation/llm_client.py`
- [X] T036 [P] [US3] Create `src/frontend/app/skills/page.tsx` + `src/frontend/components/SkillsPanel.tsx` + `src/frontend/components/SkillForm.tsx`: list/create/edit/delete Skills, wrapped in `AppShell`; shows a "sign in required" empty state when unauthenticated (per contracts/skills-guards-api.md's 401 behavior)
- [X] T037 [US3] Add Skill attach/detach UI to `src/frontend/components/ChatWorkspace.tsx` (or a new `src/frontend/components/SkillGuardAttachBar.tsx`): per-chat `attachedSkillIds: string[]` client-side state (data-model.md's Attachment section), sent as `skill_ids` on each query call, with a visible "attached" indicator that updates immediately on detach/delete

**Checkpoint**: A user can create, attach, and see a Skill affect generation, and see it
stop affecting generation once detached — independently of Guards/Usage.

---

## Phase 6: User Story 4 - Add a custom content rule (Priority: P4)

**Goal**: Users can create Guards (rule + refuse/warn behavior) evaluated against every
answer in addition to the built-in guardrails, real in both online and offline modes.

**Independent Test**: Create a "refuse" Guard, ask a violating question, confirm the
answer is blocked with the Guard named in `guardrails`; disable it and confirm it no
longer applies; repeat with Azure OpenAI unconfigured and confirm the offline fallback
still evaluates it.

### Tests for User Story 4

- [X] T038 [P] [US4] Unit tests for `custom_guard.py`'s offline (keyword/pattern) evaluation path in `tests/backend/test_custom_guard.py`: violating vs. compliant answer text against a sample rule
- [X] T039 [P] [US4] Unit test for `custom_guard.py`'s model-backed path in `tests/backend/test_custom_guard.py` with a mocked Azure OpenAI client, mirroring how `tests/backend/test_citation_grounding.py` mocks the same client (check that file for the existing mocking pattern before writing this)
- [X] T040 [P] [US4] `@pytest.mark.db` integration tests in `tests/backend/test_guards_router.py`: create/list/edit/delete/enable/disable a Guard; ownership isolation identical to T030's Skill tests
- [X] T041 [P] [US4] Vitest: `GuardsPanel`/`GuardForm` create/edit/enable-toggle/delete flow, in `tests/frontend/GuardsPanel.test.tsx`

### Implementation for User Story 4

- [X] T042 [P] [US4] Create `src/backend/app/schemas/guard.py`: `GuardCreate`, `GuardUpdate`, `GuardOut`, `GuardListResponse` per `contracts/skills-guards-api.md`
- [X] T043 [US4] Create `src/backend/app/routers/guards.py`: same CRUD shape as `skills.py` (T033), for Guards
- [X] T044 [US4] Register the `guards` router in `src/backend/app/main.py`
- [X] T045 [US4] Create `src/backend/app/services/guardrails/custom_guard.py` (research.md #3): dual-path evaluation mirroring `src/backend/app/services/guardrails/citation_grounding.py`'s shape — model-backed (one Azure OpenAI chat completion judging rule violation) when configured, deterministic keyword/substring-overlap fallback otherwise; returns one `GuardrailResult` per evaluated Guard
- [X] T046 [US4] In `src/backend/app/services/guardrails/pipeline.py`'s `run_post_generation_guardrails`: resolve `QueryRequest.guard_ids` (via `CurrentUser`, same ignore-unknown/foreign/disabled rule as T035) into the requesting user's enabled Guards, evaluate each via T045, append results into the existing `results` list, and set `escalate=True` when any `behavior="refuse"` Guard fails (a failing `behavior="warn"` Guard appears in `results` but doesn't force escalation) — threaded through from `query.py` and `stream_query.py`
- [X] T047 [P] [US4] Create `src/frontend/app/guards/page.tsx` + `src/frontend/components/GuardsPanel.tsx` + `src/frontend/components/GuardForm.tsx`: list/create/edit/enable-toggle/delete Guards, same "sign in required" pattern as T036
- [X] T048 [US4] Extend the attach bar from T037 to also manage `attachedGuardIds`, sent as `guard_ids` on each query call
- [X] T049 [P] [US4] Render a visible warning in `src/frontend/components/ChatThread.tsx` when a delivered answer's `guardrails` array contains a failing `behavior="warn"` Guard (refuse-failures already surface via the existing escalation UI)

**Checkpoint**: Guards are fully real end-to-end, in both online and offline modes,
independent of Usage.

---

## Phase 7: User Story 5 - See workspace activity at a glance (Priority: P5)

**Goal**: A real Usage page showing document/query/escalation activity already recorded
by the system, including finally writing to `query_logs`.

**Independent Test**: Perform a few real actions, confirm the Usage page's figures change
to match, comparing against the Documents/Chats pages directly.

### Tests for User Story 5

- [X] T050 [P] [US5] `@pytest.mark.db` integration test in `tests/backend/test_usage_router.py`: seed known papers/query_logs/escalations rows, assert `GET /api/v1/usage`'s figures match exactly; assert a workspace with zero activity returns real zeros, not omitted fields
- [X] T051 [P] [US5] `@pytest.mark.db` test in `tests/backend/test_query_log_writes.py` (or extend an existing query-route test file): confirm `POST /api/v1/query` and `/query/stream` each write exactly one `QueryLog` row per request, with `owner_id` set when `CurrentUser` resolves and `NULL` otherwise
- [X] T052 [P] [US5] Vitest: `UsageDashboard` renders figures from a mocked `GET /api/v1/usage` response, including the zero-activity empty state, in `tests/frontend/UsageDashboard.test.tsx`

### Implementation for User Story 5

- [X] T053 [US5] In `src/backend/app/routers/query.py` and `src/backend/app/services/streaming/stream_query.py`: construct and persist a `QueryLog` row per request (route, confidence, latency_ms, `owner_id` from `CurrentUser` if present, and a summary object — retrieved count, context tokens, guardrails-passed/failed counts — written into the existing `entities` JSONB column per `data-model.md`)
- [X] T054 [US5] Create `src/backend/app/schemas/usage.py`: `UsageSnapshot` response shape per `contracts/usage-api.md`
- [X] T055 [US5] Create `src/backend/app/routers/usage.py`: `GET /api/v1/usage`, no auth required, aggregating `papers`/`query_logs`/`escalations` exactly as specified in `data-model.md`'s Usage Snapshot section
- [X] T056 [US5] Register the `usage` router in `src/backend/app/main.py`
- [X] T057 [P] [US5] Create `src/frontend/app/usage/page.tsx` + `src/frontend/components/UsageDashboard.tsx`: renders `GET /api/v1/usage`'s figures using the stat-card/chart component styles from US1's theme, wrapped in `AppShell`
- [X] T058 [US5] Update `src/frontend/components/OverviewDashboard.tsx` (T019) to pull its stat-card figures from `GET /api/v1/usage` instead of the US1-era ad hoc counts, now that real aggregate data exists

**Checkpoint**: All five user stories are independently functional and demonstrable; the
full spec is implemented.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T059 [P] Sweep `src/frontend` for any remaining literal hex colors or the old font names outside `globals.css`'s token definitions (the class of bug already found and fixed once in `LoginExperience.tsx` during the prior theme pass) — grep for `#[0-9a-fA-F]{6}` and fix any hit
- [X] T060 [P] Update `src/backend/.env.example` if any new optional settings were introduced during implementation (none are currently planned per research.md, but confirm)
- [X] T061 Run `uv run pytest` (backend, DB-free + `@pytest.mark.db`) and `uv run ruff check .` in `src/backend`; fix any failures
- [X] T062 Run `npx tsc --noEmit`, `npm run lint`, `npm run test`, and a production build in `src/frontend`; fix any failures
- [X] T063 Walk through `specs/004-graphite-workspace-redesign/quickstart.md` end-to-end (all 7 sections) against a real Auth0 tenant and both an Azure-OpenAI-configured and Azure-OpenAI-unconfigured backend; fix any drift between the plan's assumptions and actual behavior
- [X] T064 Update `CLAUDE.md`'s repo-layout/feature-status notes if the Skills/Guards/Usage routers or the theme name need to be reflected there (matching how prior features updated onboarding docs)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies. T001–T005 can all proceed in parallel except T003 (needs T001+T002) and T005 (needs T004).
- **Foundational (Phase 2)**: Depends on Setup (T001–T005 for the schema T006 doesn't need, but T007 doesn't need Setup at all — only listed here because every story needs it). BLOCKS all user stories.
- **User Story 1 (Phase 3)**: Depends on Foundational only; touches no backend route file, so it can proceed fully in parallel with Phases 4–7 once Phase 2 is done.
- **User Story 2 (Phase 4)**: Depends on Foundational (T007–T009 specifically). Independent of US1 in principle, but `DevToolsDock` visually lives inside the US1 shell — sequence US1's `AppShell`/token work (T013) before US2's dock styling for a clean visual result, even though there's no hard code dependency.
- **User Story 3 (Phase 5)**: Depends on Foundational (T006 for `CurrentUser`, T007 for `skill_ids`). Its route-file edit (T035) lands in the same two files as US4's (T046) and US5's (T053) — do these three sequentially, not in parallel, even though each edit is additive and non-overlapping in practice (same caution as `specs/003-auth0-access-tier`'s shared-route-file note).
- **User Story 4 (Phase 6)**: Depends on Foundational (T006, T007) and, for its route-file edit (T046), should land after T035 (US3) per the note above.
- **User Story 5 (Phase 7)**: Depends on Foundational (T004/T005's `owner_id` column, T006). Its route-file edit (T053) should land after T035 and T046. T058 additionally depends on T019 (US1's Overview page) and T055 (this phase's own Usage endpoint).
- **Polish (Phase 8)**: Depends on all desired stories being complete.

### Parallel Opportunities

- T001, T002, T004 (Setup schema/model files) in parallel; T003 waits on T001+T002, T005 waits on T004.
- T007, T008 (Foundational schema additions) in parallel with each other, after T006.
- T011 (CurrentUser unit tests) in parallel with T007/T008 — different files.
- Once Foundational is done: all of US1 (Phase 3) can run in parallel with US2/US3/US4/US5's non-route-file tasks (CRUD routers, schemas, frontend pages/tests) — only the three query.py/stream_query.py edits (T035, T046, T053) must be sequential.
- Within US3: T032 (schema) parallel with T036 (frontend scaffolding); T029/T030 (backend tests) parallel with T031 (frontend test).
- Within US4: T038/T039/T040/T041 all parallel with each other (four different test files).
- Within US5: T050/T051/T052 all parallel with each other.

---

## Parallel Example: Foundational phase

```bash
# After T006 (CurrentUser) lands, these proceed together:
Task: "Add guardrails field to QueryResponse in src/backend/app/schemas/query.py"
Task: "Add guardrails field to DoneEvent in src/backend/app/services/streaming/events.py"
Task: "Unit tests for CurrentUser in tests/backend/test_current_user.py"
```

## Parallel Example: User Story 1 (fully independent of other stories once Foundational is done)

```bash
Task: "Replace :root token block in src/frontend/app/globals.css with Graphite palette"
Task: "Swap Google Fonts in src/frontend/app/layout.tsx to Sora/IBM Plex Sans/JetBrains Mono"
Task: "Vitest: AppShell renders nav items and switches active section, in tests/frontend/AppShell.test.tsx"
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: every page uses the new theme and shell consistently (SC-001, SC-002)
5. Deploy/demo if ready — this alone is a complete, shippable visual overhaul with zero new backend risk

### Incremental Delivery

1. Setup + Foundational → identity mechanism and contract fields exist, fully unit-tested, nothing behavior-visible yet.
2. User Story 1 → new look and persistent nav ships; lowest risk, no new data.
3. User Story 2 → chat inspection moves to the dock; still no new data model, just wiring the already-added `guardrails` field and relayouting existing components.
4. User Story 3 → Skills ship; first new data model and first real use of `CurrentUser`.
5. User Story 4 → Guards ship; reuses the CRUD pattern and `CurrentUser` wiring US3 already proved out.
6. User Story 5 → Usage ships; reuses `CurrentUser` for `owner_id` attribution but is itself unauthenticated, and finally makes `query_logs` a real, written-to table.
7. Polish → sweep, full test suite, quickstart validation end to end.

---

## Notes

- [P] tasks touch different files with no unfinished dependency between them.
- T035, T046, and T053 intentionally share the same two route files
  (`query.py`/`stream_query.py`) rather than each story duplicating the request-handling
  flow — see the Phase Dependencies note above. This is the same deliberate exception
  `specs/003-auth0-access-tier`'s tasks.md documented for its own US1/US2 route wiring.
- T006 (`CurrentUser`) is the single most load-bearing task in this feature — it is the
  entire enforcement point for the new constitution Principle IX. Keep it one
  self-contained, exhaustively-tested function, exactly as T006 in
  `specs/003-auth0-access-tier` did for `resolve_ai_permission`'s Principle VII
  enforcement (the fail-open counterpart to this fail-closed one).
- T045 (`custom_guard.py`) should be reviewed side-by-side with `citation_grounding.py`
  before writing it — the two must stay structurally parallel (same dual-path shape,
  same never-silently-skip guarantee) since a future reviewer will compare them.
