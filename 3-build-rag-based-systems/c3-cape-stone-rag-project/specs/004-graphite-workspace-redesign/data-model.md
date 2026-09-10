# Data Model: Graphite Workspace Redesign

Two new tables (migration `0006_skills_guards`), one additive column on an existing but
previously-unused table (migration `0007_query_log_ownership`), and one additive field on
an existing response schema (no migration — see `contracts/query-response-extension.md`).

## Skill (new table `skills`)

| Column         | Type                        | Notes                                              |
|----------------|-----------------------------|-----------------------------------------------------|
| `skill_id`     | UUID, PK, default uuid4     |                                                     |
| `owner_id`     | Text, NOT NULL, indexed     | Auth0 `sub` claim from `CurrentUser` — see research.md #1 |
| `name`         | Text, NOT NULL              |                                                     |
| `instructions` | Text, NOT NULL              | Prepended into the generation prompt when attached |
| `enabled`      | Boolean, NOT NULL, default true | A disabled Skill stays listed but is never applied, even if still attached to a chat |
| `created_at`   | DateTime, server default now |                                                    |
| `updated_at`   | DateTime, nullable, updated on edit |                                             |

**Validation**: `name` 1–120 chars; `instructions` 1–4000 chars (same order of magnitude
as `ConversationMessage.content`'s existing 4000-char cap).

**Ownership**: every query/mutation filters `WHERE owner_id = :current_user_id` — never a
post-fetch filter (same structural requirement as Constitution Principle VI's session
isolation, applied to the new identity axis).

## Guard (new table `guards`)

| Column        | Type                        | Notes                                              |
|---------------|-----------------------------|-----------------------------------------------------|
| `guard_id`    | UUID, PK, default uuid4     |                                                     |
| `owner_id`    | Text, NOT NULL, indexed     | Same `CurrentUser` id as Skill                     |
| `name`        | Text, NOT NULL              |                                                     |
| `rule`        | Text, NOT NULL              | Plain-language rule text, evaluated per research.md #3 |
| `behavior`    | Enum(`refuse`, `warn`), NOT NULL, default `refuse` |                              |
| `enabled`     | Boolean, NOT NULL, default true |                                                 |
| `created_at`  | DateTime, server default now |                                                    |
| `updated_at`  | DateTime, nullable, updated on edit |                                             |

**Validation**: `name` 1–120 chars; `rule` 1–1000 chars (a rule is a short sentence, not a
document — kept well below Skill's instruction cap deliberately).

**State transition**: `enabled` toggles independently of edits; disabling never deletes
the row (matches Skill).

## QueryLog (existing table `query_logs`, additive column)

| Column     | Type              | Notes                                                        |
|------------|-------------------|---------------------------------------------------------------|
| `owner_id` | Text, **nullable**| NEW. `CurrentUser`'s id when the request carried a valid token, else `NULL` (anonymous/offline query) — mirrors `Paper.owner_session_id`'s existing nullable pattern for the shared corpus. |

No new columns beyond `owner_id`: retrieval/guardrail summary figures needed by the Usage
page (research.md #5) are written into the existing `entities: JSONB` column as
`{"retrieved": int, "context_tokens": int, "guardrails_passed": int, "guardrails_failed": int}`,
alongside whatever routing already stores there — additive keys, not a new column.

## Chat Skill/Guard Attachment (frontend-only, not a new table)

Not persisted server-side (research.md #4). Represented in the existing chat-session
frontend state (`ChatWorkspace.tsx`) as two id arrays per chat —
`attachedSkillIds: string[]` and `attachedGuardIds: string[]` — sent with each
`POST /api/v1/query`/`/query/stream` call for that chat (see
`contracts/query-response-extension.md` for the new request fields). Lost when the
chat itself is lost (page reload), same lifecycle as the rest of the chat's client state
today.

## Usage Snapshot (derived, not stored)

`GET /api/v1/usage` computes and returns, on every call, from existing tables only:

- `documents_indexed`: `COUNT(*)` from `papers` where `upload_status IS NULL` (the
  seeded shared corpus, always indexed) or `upload_status = 'ready'` (mirrors the
  existing status enum in `app/db/models/paper.py`).
- `documents_by_status`: counts grouped by `upload_status` (ready/processing/failed).
- `queries_last_24h` / `queries_last_7d`: `COUNT(*)` from `query_logs` filtered by
  `created_at`.
- `queries_by_route`: counts grouped by `query_logs.route`.
- `avg_confidence_last_7d`: `AVG(confidence)` from `query_logs` over the same window.
- `open_escalations` / `resolved_escalations`: counts grouped by `escalations.status`.

No per-user scoping (workspace-wide, per spec's "team running ResearchHub" framing) and
no new tracking table — a read-only aggregate query, recomputed per request (traffic
volume here doesn't justify caching).
