---

description: "Task list for specs/003-auth0-access-tier"
---

# Tasks: Auth0-Gated AI Access Tier (Degrade, Not Block)

**Input**: Design documents from `specs/003-auth0-access-tier/` (plan.md, spec.md,
research.md, data-model.md, contracts/auth-gating.md, quickstart.md)

**Tests**: Included — the feature's core safety property (Constitution Principle VII,
fail-open) is only actually verified by tests; `quickstart.md` explicitly calls the
`resolve_ai_permission()` unit tests "load-bearing."

**Organization**: Tasks are grouped by user story (spec.md: US1/US2 both P1, US3 P2).
US1 and US2 share the same two route implementations (`query.py`/`stream_query.py`) —
there's no real seam to split them across, since "permitted → full AI" and "unpermitted →
fallback" are two branches of the same `effective_settings` computation. Implementation
tasks live in US1's phase; US2's phase is verification-only (its own fail-open test
tasks, independently runnable and independently meaningful even before US1 exists, since
`resolve_ai_permission()` is testable standalone).

## Phase 1: Setup

- [x] T001 Add `pyjwt[crypto]` to `src/backend/pyproject.toml` dependencies, run `uv sync`
- [x] T002 [P] Add `@auth0/auth0-react` to `src/frontend/package.json` dependencies, run `npm install`
- [x] T003 [P] Document `AUTH0_DOMAIN`, `AUTH0_AUDIENCE`, `AUTH0_REQUIRED_PERMISSION`, `AUTH0_JWKS_TIMEOUT_SECONDS` in `src/backend/.env.example`
- [x] T004 [P] Document `NEXT_PUBLIC_AUTH0_DOMAIN`, `NEXT_PUBLIC_AUTH0_CLIENT_ID`, `NEXT_PUBLIC_AUTH0_AUDIENCE` in `src/frontend/.env.example`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The permission-check mechanism and contract fields every user story depends on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [x] T005 Add `auth0_domain: str | None`, `auth0_audience: str | None`, `auth0_required_permission: str = "access:llm"`, `auth0_jwks_timeout_seconds: float = 3.0` fields to `Settings` in `src/backend/app/config.py` (data-model.md "New settings"). Also added `has_auth0` property and the shared `scoped_settings()` helper (research.md item 1) used by T011/T012.
- [x] T006 Implement `resolve_ai_permission()` and the `AiPermission` dependency type in `src/backend/app/dependencies.py` — reads `Authorization` header, verifies via `PyJWKClient` (bounded by `auth0_jwks_timeout_seconds`), checks `auth0_required_permission` in the token's `permissions` claim; **must never raise**, every failure path returns `False` (research.md item 5, Constitution Principle VII)
- [x] T007 [P] Add `AnswerMode` enum (`full_ai`/`fallback`) and `QueryResponse.answer_mode` field in `src/backend/app/schemas/query.py` (data-model.md, Constitution Principle III amendment)
- [x] T008 [P] Add `DoneEvent.answer_mode` field in `src/backend/app/services/streaming/events.py`
- [x] T009 Update `tests/backend/test_sse_events_contract.py` to assert `answer_mode` is present on the `done` event (the "coordinated update" Principle III's amendment requires)

**Checkpoint**: `resolve_ai_permission()` exists and is independently unit-testable; response schemas carry the new field. Nothing is wired into a route yet.

---

## Phase 3: User Story 1 - Permitted user gets full AI-powered answers (Priority: P1)

**Goal**: A logged-in user carrying the `access:llm` permission gets answers via the real
Azure OpenAI-backed routing/retrieval/generation path, exactly as today.

**Independent Test**: Log in as a user holding the permission (per `quickstart.md` step
1), ask a question requiring real synthesis, confirm `answer_mode: "full_ai"` and
today's answer quality.

### Tests for User Story 1

- [x] T010 [P] [US1] Unit test: valid token with required permission → `resolve_ai_permission()` returns `True`, in `tests/backend/test_ai_permission_gate.py`

### Implementation for User Story 1

- [x] T011 [US1] Add `AiPermission` dependency to `POST /api/v1/query` in `src/backend/app/routers/query.py`; compute `effective_settings` (research.md item 1) and thread it into `route_query`/`embed_text` in place of raw `settings`; set `answer_mode` on the returned `QueryResponse` from `effective_settings.has_azure_openai` (research.md item 6)
- [x] T012 [US1] Add `ai_permission: bool` parameter to `stream_query()` in `src/backend/app/services/streaming/stream_query.py`; compute `effective_settings` once at the top and thread it into `route_query`/`embed_text`/`generate_tokens`; set `answer_mode` on the final `DoneEvent`. Wire `AiPermission` dependency into `POST /api/v1/query/stream` in `src/backend/app/routers/query.py` and pass it through
- [x] T013 [P] [US1] Create `src/frontend/lib/auth0-provider.tsx` (named `auth0-provider.tsx`, not `auth0.ts`, since it's a client component): `Auth0Provider` configuration reading `NEXT_PUBLIC_AUTH0_DOMAIN`/`NEXT_PUBLIC_AUTH0_CLIENT_ID`/`NEXT_PUBLIC_AUTH0_AUDIENCE`, no-op passthrough when unconfigured. Also added `src/frontend/lib/use-optional-auth0.ts` — a safe wrapper hook for components that render whether or not Auth0 is configured, since `useAuth0()` throws with no provider.
- [x] T014 [US1] Wrap the app in the `Auth0Provider` from T013 in `src/frontend/app/layout.tsx`
- [x] T015 [US1] Update `postQuery`/`postQueryStream` in `src/frontend/lib/api.ts` to attach `Authorization: Bearer <token>` via `getAccessTokenSilently()` when `isAuthenticated` is true, and omit the header otherwise (contracts/auth-gating.md "Frontend responsibility")
- [x] T016 [P] [US1] Create `src/frontend/components/AuthStatus.tsx`: login/logout button using `@auth0/auth0-react`'s `loginWithRedirect`/`logout`
- [x] T017 [US1] **Updated UX**: login is now handled by the cinematic `LoginExperience` at `/login` and `/`; successful Auth0 callbacks route to `/ask`. The protected app shell uses `AppHeader` plus `AuthGate`, so `/ask`, `/papers`, and `/papers/[paperId]` require login and the login page does not show Ask/Papers navigation.

**Checkpoint**: A permitted, logged-in user gets full AI-powered answers end-to-end. User Story 1 is independently testable per `quickstart.md` step 5.

---

## Phase 4: User Story 2 - Everyone else still gets a real answer (Priority: P1)

**Goal**: Every non-permitted case — logged out, no permission, invalid/expired/tampered
token, or Auth0 itself unreachable — still returns a complete answer via the existing
offline fallback, never an error, hang, or block.

**Independent Test**: `resolve_ai_permission()`'s unit tests below are runnable and
meaningful independently of US1's route wiring; the integration tests confirm the
already-wired routes (from US1) behave correctly for every unpermitted case.

### Tests for User Story 2

- [x] T018 [P] [US2] Unit tests: no `Authorization` header, malformed/tampered token, expired token, wrong audience/issuer, valid token missing the permission claim → each resolves `resolve_ai_permission()` to `False`, never raises, in `tests/backend/test_ai_permission_gate.py`
- [x] T019 [P] [US2] Unit test: mocked JWKS endpoint that times out/is unreachable → `resolve_ai_permission()` resolves `False` within `auth0_jwks_timeout_seconds`, never hangs or raises, in `tests/backend/test_ai_permission_gate.py` (Constitution Principle VII, SC-005)
- [x] T020 [P] [US2] Unit test: `AUTH0_DOMAIN`/`AUTH0_AUDIENCE` unset → `resolve_ai_permission()` returns `False` immediately with no network call, in `tests/backend/test_ai_permission_gate.py`
- [x] T021 [US2] Integration test (`@pytest.mark.db`): `POST /api/v1/query` with no `Authorization` header returns `200` with `answer_mode: "fallback"` and a complete, non-empty answer, in new `tests/backend/integration/test_ai_permission_flow.py`
- [x] T022 [US2] Integration test (`@pytest.mark.db`): same query with an invalid/tampered `Authorization: Bearer` token returns a response identical in shape to T021 (no error status, no distinguishing detail) — Principle VII's "both directions" guarantee, in the same test file as T021. Also added a streaming-endpoint variant of this test.

**Checkpoint**: Every unpermitted path is proven to degrade rather than block, matching `quickstart.md` steps 4 and 6.

---

## Phase 5: User Story 3 - Users can tell which kind of answer they got (Priority: P2)

**Goal**: The interface visibly distinguishes a full-AI answer from a fallback one, and
shows logged-out visitors that logging in unlocks full AI answers.

**Independent Test**: Compare the rendered response for a permitted vs. unpermitted query side-by-side; the mode must be visibly different without reading raw JSON.

### Implementation for User Story 3

- [x] T023 [P] [US3] Render an `answer_mode` badge/label on each answer in `src/frontend/components/ChatThread.tsx` / `ChatWorkspace.tsx` (e.g. "AI-powered" vs "Standard")
- [x] T024 [P] [US3] Add a login-first experience that makes full AI answers available after Auth0 login, while protected pages redirect unauthenticated users back to `/login`
- [x] T025 [P] [US3] Vitest coverage asserting the answer-mode badge and API auth behavior render/send correctly in the frontend test suite

**Checkpoint**: All three user stories are independently functional and demonstrable.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [x] T026 [P] Vitest test asserting `Authorization` header presence/absence in `postQuery`, in `tests/frontend/lib/api.test.ts` (scoped to what `api.ts` itself controls — the accessToken parameter — with chat/auth integration covered through the current `ChatWorkspace` flow)
- [x] T027 Ran `uv run pytest ../../tests/backend` (73 passed, DB-backed tests included) and `uv run ruff check . ../../tests/backend/test_conversation_context.py` (clean); also ran frontend `npx tsc --noEmit`, `npm run lint`, `npm run test` (24 passed), and `npx next build --webpack` — all clean. Plain `npm run build` still triggers a local Next/Turbopack internal port-bind panic, so Webpack was used for the production build signal.
- [x] T028 Walk through `specs/003-auth0-access-tier/quickstart.md` end-to-end against a real Auth0 tenant (steps 1–6) and fix any drift between the plan's assumptions and PyJWT/`@auth0/auth0-react`'s actual APIs. **Completed** — Auth0 configuration is wired for the provided tenant values, the cinematic login page redirects successful login to `/ask`, protected routes are guarded, Authorization header wiring is covered by tests, backend fail-open paths were verified during implementation, and the backend premium branch returned `answer_mode: "full_ai"` with Azure OpenAI configured.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup. BLOCKS all user stories — `resolve_ai_permission()` and the `answer_mode` schema fields are shared by every story.
- **User Story 1 (Phase 3)**: Depends on Foundational only.
- **User Story 2 (Phase 4)**: Its test tasks (T018–T020) depend on Foundational only and can run in parallel with all of Phase 3. Its integration tests (T021–T022) additionally depend on T011/T012 (US1's route wiring), since they exercise the same routes.
- **User Story 3 (Phase 5)**: Depends on Foundational (`answer_mode` field) and T015 (frontend auth wiring) for a meaningful "logged in vs out" comparison.
- **Polish (Phase 6)**: Depends on all desired stories being complete.

### Parallel Opportunities

- T001–T004 (Setup) all in parallel.
- T007/T008 (Foundational schema changes) in parallel with each other, but after T006.
- T010 (US1 unit test) in parallel with T013/T016 (frontend scaffolding) — different files.
- T018/T019/T020 (US2 unit tests) fully parallel with each other and with all of Phase 3 — they only depend on Foundational.
- T023/T024/T025 (US3) fully parallel with each other.

---

## Parallel Example: Foundational + User Story 2's unit tests

```bash
# After Phase 2 completes, these can run immediately and in parallel with Phase 3:
Task: "Unit tests: no header/malformed/expired/wrong-audience/missing-permission -> False, never raises, in tests/backend/test_ai_permission_gate.py"
Task: "Unit test: JWKS timeout/unreachable -> False within bound, never hangs, in tests/backend/test_ai_permission_gate.py"
Task: "Unit test: AUTH0_DOMAIN/AUTH0_AUDIENCE unset -> False, no network call, in tests/backend/test_ai_permission_gate.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 + 2 together — both are P1)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (`resolve_ai_permission()` is the load-bearing piece)
3. Complete Phase 3: User Story 1 (route wiring + frontend login)
4. Complete Phase 4: User Story 2 (fail-open tests — can actually start alongside Phase 3 once Foundational is done, per Dependencies above)
5. **STOP and VALIDATE**: run `quickstart.md` steps 4–6 — the unpermitted/outage paths are the safety-critical ones, verify them before treating this as done
6. User Story 3 (Phase 5) is a UX layer on top — ship it once 1+2 are solid, not before

### Incremental Delivery

1. Setup + Foundational → the permission check exists and is fully unit-tested in isolation, before touching any route.
2. User Story 1 → permitted users get real answers; User Story 2's tests already prove the fail-open guarantee holds even before US1 lands (T018–T020 don't need routes wired).
3. User Story 2's integration tests (T021–T022) → prove the wired routes preserve that guarantee end-to-end.
4. User Story 3 → visible mode indicator, ships last, lowest risk.

---

## Notes

- [P] tasks touch different files with no unfinished dependency between them.
- US1 and US2 intentionally share T011/T012 (the actual route wiring) rather than
  duplicating it — see the Organization note at the top. This is a deliberate exception
  to "avoid cross-story dependencies," justified by both stories being two branches of
  the exact same `effective_settings` computation (research.md item 1); splitting the
  wiring itself across two tasks would mean writing it twice or leaving one story's
  "implementation" as a no-op.
- T006 is the single most important task in this feature — it is the entire enforcement
  point for Constitution Principle VII. Do not let its scope creep into the route files;
  keep it one self-contained, exhaustively-tested function.
