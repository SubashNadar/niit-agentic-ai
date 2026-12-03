# Implementation Plan: Graphite Workspace Redesign

**Branch**: `004-graphite-workspace-redesign` | **Date**: 2026-09-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-graphite-workspace-redesign/spec.md`

## Summary

Replace the frontend's current "Broadsheet" theme with the mockup's "Graphite" dark
design system (colors, typefaces, shared component styles) across every screen, wrap all
authenticated screens in a persistent top-bar + sidebar navigation shell, restructure the
chat screen's side-rail pipeline inspector into a resizable bottom dev-tools dock
(Sources/Retrieval/Context/Guards tabs), and add three real new features behind that
shell: **Skills** (user-authored reusable generation instructions), **Guards**
(user-authored content rules enforced via the same real, dual-path pattern as the
existing citation-grounding guardrail), and **Usage** (a real analytics page over
existing-but-currently-unwritten `query_logs` data plus existing `papers`/`escalations`
data). Skills/Guards ownership requires introducing the codebase's first genuine
authenticated-identity concept (research.md #1) — a deliberate, narrowly-scoped exception
to the fail-open pattern everything else in this app follows, because it protects
per-user data rather than gating AI cost.

## Technical Context

**Language/Version**: Python 3.12 (backend, `uv`) / TypeScript, Next.js 15 App Router
(frontend) — unchanged, per constitution's locked stack.

**Primary Dependencies**: No new dependencies. Backend reuses FastAPI, SQLAlchemy 2.0,
Alembic, the existing Azure OpenAI client (`app/services/generation/llm_client.py`, for
the Guard LLM-judge path) and `pyjwt`/`PyJWKClient` (already used by
`resolve_ai_permission`, reused by the new `CurrentUser`). Frontend reuses `next/font/
google` (new font families, same mechanism), Tailwind, and the existing SSE
fetch/ReadableStream client.

**Storage**: PostgreSQL. Two new tables (`skills`, `guards`) and one new nullable column
(`query_logs.owner_id`) — see `data-model.md`. No new datastore.

**Testing**: pytest (DB-free unit + `@pytest.mark.db` integration, unchanged convention)
on the backend; Vitest + Testing Library + msw on the frontend — unchanged conventions,
new test files only.

**Target Platform**: Unchanged — Render (backend, Docker Blueprint), Vercel (frontend),
local docker-compose/`uv`/`npm` for dev.

**Project Type**: Web application (existing FastAPI backend + Next.js frontend split).

**Performance Goals**: No new backend performance targets. Client-side: dock open/close/
tab-switch and sidebar navigation must feel instant (no network round-trip — both reuse
data already fetched for the current screen/answer).

**Constraints**: Guard evaluation must be offline-safe (dual-path, never silently
skipped) exactly like citation-grounding, per constitution Principle IV's spirit. Skills/
Guards/Usage endpoints require a real Auth0 login and correctly return `401` without one
— see Constitution Check below for why this is a deliberate divergence from Principle
VII's fail-open pattern, not a violation of it (VII is scoped to the AI-cost gate only).

**Scale/Scope**: 4 new frontend pages (Overview, Skills, Guards, Usage) + 1 restructured
page (Chat, side-rail → bottom dock) + a global theme/typography replacement touching
every existing component + 2 new backend DB tables + 3 new routers (`skills`, `guards`,
`usage`) + 1 new guardrail module (`custom_guard.py`) + 1 new auth dependency
(`CurrentUser`) + 1 additive request/response/SSE contract change + wiring `query_logs`
writes that don't happen today.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design below.*

| Principle | Assessment |
|---|---|
| I. Hybrid retrieval never single-mode | **Unaffected.** No retrieval code path is touched. |
| II. Citation-grounding never bypassed | **Unaffected.** New Guards run *in addition to* the four built-in guardrails (`run_post_generation_guardrails` gains entries, loses none); citation-grounding's own logic/threshold is untouched. |
| III. Structured response contract | **Additive change, following the contract's own sanctioned path.** `QueryResponse`/`DoneEvent` gain `guardrails: list[GuardrailResult]` (contracts/query-response-extension.md) — the same shape of change as the `answer_mode` addition this principle already documents as its precedent (v1.2.0). **Needs a matching amendment-history entry once implemented**, same as that precedent — flagged for the user, not silently done (see below). |
| IV. Phase-2 stubs loud, never silent no-ops | **Unaffected**, and the new Guard evaluation is real from day one (no stub) — it copies citation-grounding's existing dual-path (model-backed / deterministic-offline) shape rather than introducing a third pattern. |
| V. Confidence gates prevent confidently-wrong answers | **Unaffected.** Routing confidence gate and escalation trigger logic are untouched; a failing "refuse" Guard escalates through the exact same `PipelineResult.escalate` path the four existing guardrails already use. |
| VI. Session-scoped content isolation is structural | **Extended by the same rule, new axis.** Skill/Guard ownership is enforced as a mandatory query filter (`WHERE owner_id = :current_user_id`), never a post-fetch filter — structurally identical requirement to this principle, just keyed on Auth0 `sub` instead of `X-Session-Id`. |
| VII. AI-cost gating fails open, never closed | **Not violated — deliberately out of this principle's scope, and that boundary needs to be explicit.** `AiPermission`/`resolve_ai_permission` (the AI-cost gate) is completely unchanged and still fails open. The new `CurrentUser` dependency is a *different* gate, protecting per-user private data (Skills/Guards/their attachment), and it is intentionally fail-**closed** (`401`) on every verification failure — the opposite behavior, for a different reason. This is a genuinely new category of gate this codebase has never had before (today *nothing* requires real authentication). **This is exactly the kind of decision worth a checkpoint before tasks/implementation** — see "Proposed constitution amendment" below. |
| VIII. Observability is a side-channel | **Unaffected**, and the Guard LLM-judge call (when made) is wrapped in the same Langfuse tracing span as other generation calls, for consistency — not gated by it. |

**Gate result**: PASS, with two items (III, VII) requiring a documented constitution
amendment before/alongside implementation, matching how v1.1.0/v1.2.0/v1.3.0 already
handle "real, planned scope changes" in this repo. Neither is a violation; both are
scope-expanding precedents the constitution's own Governance section requires to be
written down, not silently introduced.

### Proposed constitution amendment (v1.4.0) — for user review before `/speckit-tasks`

> Add a new principle, **IX. Data-Ownership Gates Fail Closed, Never Open**: Any endpoint
> whose entire purpose is a specific user's private data (this feature's Skills, Guards,
> and their attachment/evaluation) MUST require genuine authentication and MUST reject
> every unverifiable request with `401` — missing token, malformed/expired/tampered
> token, wrong audience/issuer, or JWKS unreachable all resolve to "rejected," never to
> "proceed unscoped." This is the deliberate opposite of Principle VII, which governs a
> different gate (the AI-generation cost/permission check) for a different reason (a
> missing permission there degrades an answer's quality, not its privacy). A future
> feature must not conflate the two: gating AI cost fails open; gating private data fails
> closed.
>
> Also extend Principle III's note to record the `guardrails` field addition, the same
> way the `answer_mode` addition is recorded there today.

I have **not** edited `constitution.md` myself — amendments in this repo have so far
always been proposed alongside a specific spec and confirmed before tasks/implementation
(see Amendment history v1.1.0–v1.3.0). Confirm or adjust the wording above before I run
`/speckit-tasks`.

## Project Structure

### Documentation (this feature)

```text
specs/004-graphite-workspace-redesign/
├── plan.md                        # This file
├── research.md                    # Phase 0 output
├── data-model.md                  # Phase 1 output
├── quickstart.md                  # Phase 1 output
├── contracts/
│   ├── skills-guards-api.md
│   ├── query-response-extension.md
│   └── usage-api.md
└── tasks.md                       # Phase 2 output (/speckit-tasks — not yet created)
```

### Source Code (repository root)

```text
src/backend/
├── app/
│   ├── db/models/
│   │   ├── skill.py                       # NEW
│   │   └── guard.py                       # NEW
│   ├── schemas/
│   │   ├── skill.py                       # NEW (request/response shapes)
│   │   └── guard.py                       # NEW
│   ├── routers/
│   │   ├── skills.py                      # NEW — CRUD, requires CurrentUser
│   │   ├── guards.py                      # NEW — CRUD, requires CurrentUser
│   │   ├── usage.py                       # NEW — GET aggregate, no auth
│   │   └── query.py                       # MODIFIED — resolve skill_ids/guard_ids, write QueryLog, return guardrails
│   ├── services/
│   │   ├── guardrails/
│   │   │   ├── custom_guard.py            # NEW — dual-path Guard evaluation
│   │   │   └── pipeline.py                # MODIFIED — fold custom_guard results in
│   │   ├── generation/
│   │   │   └── llm_client.py              # MODIFIED — prepend attached Skill instructions
│   │   └── streaming/
│   │       ├── events.py                  # MODIFIED — DoneEvent.guardrails
│   │       └── stream_query.py            # MODIFIED — same additions as query.py
│   ├── dependencies.py                    # MODIFIED — new CurrentUser dependency
│   └── schemas/
│       ├── query.py                       # MODIFIED — QueryRequest.skill_ids/guard_ids, QueryResponse.guardrails
│       └── guardrail.py                   # unchanged (GuardrailResult reused as-is)
├── alembic/versions/
│   ├── 0006_skills_guards.py              # NEW migration
│   └── 0007_query_log_ownership.py        # NEW migration
└── tests/backend/
    ├── test_current_user.py               # NEW
    ├── test_custom_guard.py               # NEW
    ├── test_skills_router.py              # NEW (@pytest.mark.db for ownership isolation)
    ├── test_guards_router.py              # NEW (@pytest.mark.db)
    └── test_usage_router.py               # NEW (@pytest.mark.db)

src/frontend/
├── app/
│   ├── globals.css                        # MODIFIED — full Graphite token replacement
│   ├── layout.tsx                         # MODIFIED — new font loads (Sora/IBM Plex Sans/JetBrains Mono)
│   ├── overview/page.tsx                  # NEW
│   ├── skills/page.tsx                    # NEW
│   ├── guards/page.tsx                    # NEW
│   ├── usage/page.tsx                     # NEW
│   └── (existing ask/papers/settings pages)  # MODIFIED — wrapped in new AppShell, restyled
├── components/
│   ├── AppShell.tsx                       # NEW — topbar + sidebar, replaces current page-local headers
│   ├── DevToolsDock.tsx                   # NEW — resizable bottom dock, tabs
│   ├── SkillsPanel.tsx / SkillForm.tsx     # NEW
│   ├── GuardsPanel.tsx / GuardForm.tsx     # NEW
│   ├── UsageDashboard.tsx                 # NEW
│   ├── ChatWorkspace.tsx                  # MODIFIED — dock instead of side rail, skill/guard attachment UI
│   ├── PipelineInspector.tsx              # MODIFIED — becomes dock tab content, not a rail
│   ├── LoginExperience.tsx                # MODIFIED — restyled to mockup's login screen
│   └── (Button/Badge/Card-equivalents)    # MODIFIED — Graphite token classes
└── tests/frontend/
    ├── AppShell.test.tsx                  # NEW
    ├── DevToolsDock.test.tsx              # NEW
    ├── SkillsPanel.test.tsx               # NEW
    ├── GuardsPanel.test.tsx               # NEW
    └── UsageDashboard.test.tsx            # NEW
```

**Structure Decision**: Existing single-backend/single-frontend layout is unchanged (no
new services, no new repos). All additions slot into the existing `app/{db,schemas,
routers,services}` and `components/`/`app/` conventions already used by
`specs/002-user-paper-upload` and `specs/003-auth0-access-tier`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| New fail-closed auth gate (`CurrentUser`), the first real authentication requirement in this codebase | Skills/Guards are private per-user data (spec FR-018); every existing gate in this app is deliberately fail-open (Principle VII), which is correct for an AI-cost/quality gate but wrong for a privacy boundary — a fail-open "Skills" endpoint would leak or merge every visitor's Skills together | Scoping by `X-Session-Id` instead (research.md #1) — rejected, sessions expire (24h TTL) and regenerate per browser, so a user's Skills/Guards would unpredictably vanish or fork, defeating the "reusable, saved instruction" point of the feature |
| No backend chat/message persistence added, despite Skills/Guards being "attached to a chat" | Building real durable conversations (new table, migration, API) is a materially larger feature than what was scoped/asked; the existing chat UI is already client-only and this feature doesn't need to fix that to deliver Skills/Guards/dock value | Keeping attachment ids client-side only, resent per request (data-model.md's Attachment section) — accepted as the simpler path; flagged in research.md #4 as a natural following feature if durable cross-device chat history is wanted later |
