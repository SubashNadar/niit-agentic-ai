# Research: Graphite Workspace Redesign

Six technical unknowns/decisions surfaced while grounding the spec against the current
codebase. Each is resolved below; none block planning, but two (#1 and #4) are real,
user-visible architecture decisions and are called out prominently in `plan.md`'s
Constitution Check rather than buried here.

## 1. Who is "the user" that owns a Skill/Guard?

**Finding**: The backend has no persistent user-identity concept today. `X-Session-Id`
(`app/dependencies.py`) scopes uploaded papers to a browser-generated, expiring session —
not an account. `resolve_ai_permission` (Auth0) returns a bare `bool`; it verifies a JWT
but never extracts or returns the subject claim. There is no `users` table anywhere.

**Decision**: Add a new dependency, `CurrentUser`, that verifies the Auth0 access token
exactly like `resolve_ai_permission` does (same JWKS client, same RS256/audience/issuer
checks) but returns the token's `sub` claim as the owner id, and raises `HTTPException(401)`
on any verification failure (missing header, malformed/expired/tampered token, wrong
audience/issuer, JWKS unreachable). This is deliberately **not** fail-open — see
`plan.md` Constitution Check for why that's correct here and how it differs from
`AiPermission`. Skills, Guards, and Usage endpoints depend on `CurrentUser`; every other
existing endpoint is untouched and keeps today's behavior (including `AiPermission`
staying fail-open for the LLM-cost gate).

**Alternatives considered**: (a) Reuse `X-Session-Id` for ownership, matching uploads —
rejected because sessions expire (uploads use a 24h TTL) and are silently regenerated per
browser/incognito window, which would make a user's Skills/Guards vanish or fork
unpredictably; a Skill a researcher relies on needs to survive longer than an upload
session. (b) Make Skills/Guards workspace-wide (unscoped, like Papers) — rejected, it
directly contradicts spec FR-018 ("MUST NOT be visible to or usable by another user").

## 2. How do per-answer guardrail results (including new Guards) reach the frontend?

**Finding**: `run_post_generation_guardrails` already computes a full
`PipelineResult.results: list[GuardrailResult]` (name/passed/detail) for every answer, but
`QueryResponse` and the SSE `done` event never expose it — the frontend currently has no
way to show a per-guardrail breakdown at all.

**Decision**: Add one additive field, `guardrails: list[GuardrailResult]`, to
`QueryResponse` and to the SSE `DoneEvent`, following the exact precedent Constitution
Principle III already documents for `answer_mode` (specs/003-auth0-access-tier, v1.2.0):
additive, optional-to-consume, no existing field renamed or removed. `GuardrailResult`
(`app/schemas/guardrail.py`) already has the right shape and is reused as-is — no new
schema needed. See `contracts/query-response-extension.md`.

**Alternatives considered**: A separate `GET /api/v1/query/{id}/guardrails` fetch —
rejected as needless round-trip latency for data the backend already computed
synchronously during the same request.

## 3. How are per-answer Guards actually evaluated?

**Decision**: New module `app/services/guardrails/custom_guard.py`, structurally identical
to `citation_grounding.py`'s dual-path shape: when Azure OpenAI is configured, one chat
completion asks the configured model whether the answer violates the Guard's rule text
(yes/no + short reason); when unconfigured, a deterministic keyword/substring-overlap
check between the Guard's rule text and the answer (same offline-safe spirit as the
existing reranker/citation-grounding fallbacks — approximate but never skipped). Each
enabled Guard owned by the requesting user produces one `GuardrailResult` (name = the
Guard's name), appended into the same `results` list `run_post_generation_guardrails`
already returns. A `behavior: "refuse"` Guard failing sets `escalate=True` exactly like
today's four built-in guardrails; a `behavior: "warn"` Guard failing is included in
`results` (so the frontend can show the warning) but does not itself force escalation.

**Alternatives considered**: A generic rules-engine/DSL for Guard rules — rejected as
scope creep; the spec asks for plain-language rules, and an LLM-judge/keyword-overlap
pair already matches how the one existing "is this content acceptable" check
(citation-grounding) is implemented in this codebase.

## 4. Does adding Skills/Guards/Usage require real chat/session persistence?

**Finding**: There is no backend chat/message/session table. `POST /api/v1/query`
is stateless per request — the frontend resends up to the last 8 turns
(`QueryRequest.conversation`) each time. The frontend's chat list
(`ChatWorkspace.tsx`'s `archivedSessions`) is plain React state, not even
`localStorage`-backed — it does not survive a page reload today.

**Decision**: Do not add chat/message persistence in this feature — that's a materially
larger, separate concern (a full conversations backend) that the spec's Assumptions
section didn't ask for. Skill/Guard *attachment* to a chat (spec FR-008) is tracked
client-side, alongside the chat's existing in-memory state, as a list of Skill/Guard ids;
the Skill/Guard rows themselves are the durable, server-owned entities. The sidebar's
"Chats" live count (FR-003) and the Usage page's "chats held" figure (FR-015) are both
honestly scoped to what's real: FR-003's count reflects the current browser's chat list
(same scope the existing rail already has); the Usage page instead surfaces **query
volume** from `query_logs` (see #5) rather than a "chat" concept that doesn't durably
exist — documented as a resolved interpretation of FR-015, not a silent gap.

**Alternatives considered**: Building real chat/message persistence now so "chats held"
is a true historical count — rejected as materially expanding scope beyond what was
asked (a new conversations data model, migration, and API surface, versus reusing what
already exists); flagged here as a natural next feature if the user wants durable
cross-device chat history later.

## 5. Where does the Usage page's data actually come from?

**Finding**: `app/db/models/query_log.py` (`QueryLog`, table `query_logs`) is fully
defined and migrated but is **never instantiated anywhere in the codebase** — every query
today silently skips logging. `escalations` (already wired, per
`specs/001-researchhub-mvp`) and `papers` (wired) already have real, queryable rows.

**Decision**: Wire `QueryLog` writes into both `app/routers/query.py` and
`app/services/streaming/stream_query.py` (one row per request, alongside the existing
escalation-creation call), and add one nullable `owner_id: str | None` column via
migration (populated from `CurrentUser` when the request carries a valid token, `None`
for anonymous/offline requests — matching how `Paper.owner_session_id` is already
nullable for the shared seeded corpus). The Usage page (`GET /api/v1/usage`, workspace-
wide, not per-user — see spec's framing "or the team running ResearchHub") aggregates
real counts from `papers`, `query_logs`, and `escalations` — no new tracking categories,
no fabricated figures.

**Alternatives considered**: Storing full per-query guardrail/retrieval detail in
`query_logs` for later analysis — rejected as unbounded scope; `query_logs.entities`
(existing flexible `JSONB` column) already accepts a small summary object (retrieved
count, context tokens, guardrail pass/fail counts) without a schema change, which is
enough for Usage's aggregate figures.

## 6. Visual/typography source of truth

**Decision**: Port the mockup's `:root` CSS custom properties verbatim into
`src/frontend/app/globals.css`, replacing every existing "Broadsheet" token 1:1 (same
token names already used throughout the codebase — `--color-bg`, `--color-accent`, etc. —
renamed/remapped to the mockup's Graphite values), swap the Google Fonts `<link>` to
Sora + IBM Plex Sans + JetBrains Mono, and rebuild the shared button/badge/card/list-row/
chat-bubble/citation-superscript styles as Tailwind utility combinations driven by those
tokens (matching how `LoginExperience.tsx` etc. already consume tokens today, not raw
hex). No new frontend dependency — `next/font/google` already loads the three current
typefaces and swaps cleanly to the three new ones.

**Alternatives considered**: A runtime theme-switcher supporting multiple full themes
(as the mockup's own "theme picker" popover implies) — descoped per spec Assumptions to
just theme **and typeface** choice among the shipped options (not arbitrary custom
themes), keeping the token surface to what's actually needed.
