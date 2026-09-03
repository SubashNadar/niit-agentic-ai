# Implementation Plan: Auth0-Gated AI Access Tier (Degrade, Not Block)

**Branch**: `003-auth0-access-tier` | **Date**: 2026-09-02 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/003-auth0-access-tier/spec.md`

## Summary

Gate the AI-generation cost path (real Azure OpenAI routing/embedding/generation) behind
an Auth0-verified permission, while guaranteeing every unpermitted request — logged out,
no permission, invalid/expired token, or Auth0 itself unreachable — still receives a
complete answer via the app's existing offline fallback, never an error or block. The
implementation is deliberately small: a single fail-open `resolve_ai_permission()`
dependency computes one boolean per request, which is used to clone `Settings` with the
Azure fields nulled out for unpermitted requests (`research.md` item 1) — reusing the
three offline-fallback code paths that already exist (`classifier.py`, `embeddings.py`,
`llm_client.py`) completely unchanged. Roles/permissions/users are managed entirely in
Auth0, never in this app. This required a constitution amendment (v1.1.0 → v1.2.0): an
additive `answer_mode` response field (Principle III) and a new Principle VII requiring
this class of gate to fail open on every error mode, never fail closed into a block.

## Technical Context

**Language/Version**: Python 3.12 (backend, unchanged), TypeScript/Node 20+ (frontend,
unchanged)

**Primary Dependencies**: **New backend**: `pyjwt[crypto]` (JWT verification + JWKS
client, `research.md` item 2) — not on the constitution's forbidden list, no amendment
needed for this package itself. **New frontend**: `@auth0/auth0-react` (client-side-only
Auth0 SDK, `research.md` item 3). No other dependency changes.

**Storage**: Unchanged — no new tables/columns, no migration (`data-model.md`).

**Testing**: pytest unit tests for `resolve_ai_permission()` against forged/expired/
malformed tokens, absent config, and a mocked-unreachable JWKS endpoint — all DB-free,
all asserting "never raises, resolves to False." Existing
`tests/backend/test_sse_events_contract.py` updated for the new `answer_mode` field
(Principle III's "coordinated update" requirement). Vitest test for the frontend's
conditional `Authorization` header attachment.

**Target Platform**: Unchanged — Render (backend), Vercel (frontend). New env vars
(`AUTH0_DOMAIN`, `AUTH0_AUDIENCE`, `NEXT_PUBLIC_AUTH0_*`) added to the Render dashboard /
Vercel project settings, never committed (existing constitution rule, unchanged).

**Project Type**: Web application (unchanged split).

**Performance Goals**: JWKS verification adds negligible latency on the permitted path
(JWKS response is cached after first fetch, per `PyJWKClient`); the fail-open path must
resolve within the bounded timeout (`auth0_jwks_timeout_seconds`, default 3s) even when
Auth0 is fully unreachable — SC-005.

**Constraints**: `resolve_ai_permission()` must never raise and must never treat
verification failure as granted access (Principle VII, both directions). The whole
feature must remain zero-config-safe: with `AUTH0_DOMAIN`/`AUTH0_AUDIENCE` unset, behavior
is identical to today (everyone gets whatever `settings.has_azure_openai` alone would
have given them) — no crash, no behavior change beyond the new `answer_mode` field always
being present.

**Scale/Scope**: Applies only to `POST /api/v1/query` and `/query/stream`. Read-only
paper browsing and the upload feature are untouched.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against `.specify/memory/constitution.md` **v1.2.0** — this feature's own
amendment (additive `answer_mode` field under Principle III; new Principle VII). Without
that amendment, adding a response field would have been a bare Principle III violation
with no documented justification.

| Gate | Status | Note |
|---|---|---|
| I. Hybrid retrieval always dense+sparse+RRF | PASS | Untouched — this feature only changes which `Settings` object is threaded into existing retrieval/generation calls, never which retrieval functions run. |
| II. Citation-grounding guardrail never bypassed | PASS | Untouched — guardrails run identically regardless of `answer_mode`; a fallback-mode answer still goes through `run_post_generation_guardrails`. |
| III. Structured response contract | PASS (amended) | `answer_mode` is an additive, documented, versioned field per the v1.2.0 amendment — not a silent drift. `data-model.md` specifies the exact shape; `contracts/auth-gating.md` specifies both endpoints' changed bodies. |
| IV. Phase-2 stubs are loud | PASS | Untouched — no ingestion stub is affected by this feature. |
| V. Confidence gates | PASS | Untouched — `route_query`'s confidence gate runs identically under either `effective_settings`; an unpermitted request can still route anywhere the offline classifier would route it, including `CLARIFY`. |
| VI. Session-scoped content isolation | PASS | Untouched — `owner_session_id` filtering (from `specs/002-user-paper-upload`) is orthogonal to AI-permission gating; both apply independently on the same request. |
| VII. AI-cost gating fails open, never fails closed on error *(new)* | PASS by construction | `resolve_ai_permission()` is the single choke point (`research.md` item 5); every failure mode maps to `False`, never a raise. Directly tested by the unit tests listed under Testing above. |

No unresolved violations. No Complexity Tracking entries — the constitutional friction
(a new response field, a new class of non-negotiable) was resolved via a documented
amendment per the Governance section's own prescribed process.

## Project Structure

### Documentation (this feature)

```text
specs/003-auth0-access-tier/
├── plan.md                    # This file
├── research.md                # Phase 0 output: 6 resolved decisions
├── data-model.md               # Phase 1 output: new settings, new dependency, changed contract
├── contracts/auth-gating.md    # Phase 1 output: header + response/event field contract
├── quickstart.md               # Phase 1 output: Auth0 setup + permitted/unpermitted/outage walkthrough
└── tasks.md                    # Phase 2 output (/speckit-tasks — not created by this command)
```

### Source Code (repository root)

```text
src/backend/app/
  config.py                     # + auth0_domain, auth0_audience, auth0_required_permission, auth0_jwks_timeout_seconds
  dependencies.py                # + resolve_ai_permission(), AiPermission
  schemas/query.py               # + AnswerMode enum, QueryResponse.answer_mode
  services/streaming/events.py   # + DoneEvent.answer_mode
  services/streaming/stream_query.py   # + accepts ai_permission, computes effective_settings once
  routers/query.py               # + AiPermission dependency on both routes, computes effective_settings

tests/backend/
  test_ai_permission_gate.py     # new, DB-free: forged/expired/malformed tokens, no config, JWKS timeout -> all resolve False, never raise
  test_sse_events_contract.py    # updated: asserts answer_mode present on `done` event

src/frontend/
  lib/auth0.ts                   # new: Auth0Provider config wrapper
  lib/api.ts                     # + attach Authorization header from getAccessTokenSilently() when authenticated
  components/AuthStatus.tsx      # new: login/logout button, shows current mode
  app/layout.tsx                 # + wraps app in Auth0Provider

tests/frontend/
  api.test.ts                    # updated: asserts header presence/absence matches auth state
```

**Structure Decision**: Extends the existing web-application split in place, same as
`specs/002-user-paper-upload`. No new service, no new router even — this feature modifies
two existing routes rather than adding new ones, since there's nothing to CRUD; it's a
per-request computation.

## Complexity Tracking

*No constitution violations remain after the v1.2.0 amendment above — table intentionally
empty.*
