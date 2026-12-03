# Quickstart: Graphite Workspace Redesign

Assumes the base MVP, upload feature, and Auth0 access tier are already runnable
(`specs/001-researchhub-mvp`, `specs/002-user-paper-upload`,
`specs/003-auth0-access-tier`). Skills/Guards/Usage require a real Auth0 login to
exercise the "owns data" paths; the theme/shell/dock changes need no Auth0 at all.

## 1. Migrate and run

```bash
cd src/backend
uv sync
uv run alembic upgrade head   # applies 0006_skills_guards, 0007_query_log_ownership
uv run uvicorn app.main:app --reload --port 8000
```

```bash
cd src/frontend
npm install
npm run dev
```

## 2. Verify the theme shipped everywhere (SC-001)

Open `localhost:3000`, log in, and visit every page (Documents, Chats, Skills, Guards,
Usage, Settings). Confirm the Graphite palette (near-black panels, one orange accent) and
the three new typefaces (Sora/IBM Plex Sans/JetBrains Mono) render consistently, with the
top bar + sidebar shell present on every one.

## 3. Verify Skills apply to generation (SC-003)

```bash
# create a Skill (requires a valid Auth0 access token, same as specs/003's quickstart)
curl -s -X POST localhost:8000/api/v1/skills \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"name":"Bullets only","instructions":"Answer only in bullet points.","enabled":true}'
```

In the browser, attach "Bullets only" to a chat and ask a question that would normally
get a prose answer. Confirm the answer is bulleted.

## 4. Verify Guards block or warn, in both online and offline modes (SC-004)

```bash
curl -s -X POST localhost:8000/api/v1/guards \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"name":"No funding speculation","rule":"Never speculate about a paper'\''s funding source.","behavior":"refuse","enabled":true}'
```

Attach it to a chat, ask a question that would provoke funding speculation:

- **With `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` set**: the LLM-judge path
  evaluates the rule; a violating answer is refused and the response's `guardrails` array
  names the Guard with `passed: false`.
- **With those unset (offline mode)**: the deterministic keyword/pattern fallback still
  runs and still produces a real `guardrails` entry — confirm it's present, not silently
  skipped (Constitution Principle IV's spirit, extended to this new guardrail).

## 5. Verify Skills/Guards/Usage require real login (new, non-fail-open behavior)

```bash
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/api/v1/skills
# -> 401, no Authorization header at all
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/api/v1/skills \
  -H "Authorization: Bearer not-a-real-token"
# -> 401, malformed token
```

This is the opposite of `specs/003-auth0-access-tier`'s `resolve_ai_permission`
(which fails open to `"fallback"` on the same inputs) — deliberately, because these
endpoints gate private per-user data, not AI cost. See `plan.md`'s Constitution Check.

## 6. Verify the Usage page is honest, not sample data (SC-005)

```bash
curl -s localhost:8000/api/v1/usage | python -m json.tool
```

Upload a document or ask a few questions, re-run the curl, and confirm the relevant
counts changed to match — then compare against the Documents and Chats pages directly.

## 7. Verify the chat dock (SC-006)

Ask a question, open the dev-tools dock at the bottom of the chat screen, and confirm the
Sources/Retrieval/Context/Guards tabs show the same data the old side-rail
`PipelineInspector` showed, plus the new Guards tab. Drag the dock's top edge to resize
it, then collapse it, and confirm the chat transcript reflows.

## Tests

```bash
cd src/backend && uv run pytest
# DB-free: CurrentUser token verification (401 on every failure mode — the inverse of
# resolve_ai_permission's fail-open tests), custom_guard.py's dual-path evaluation
# (online + offline), Skill instruction injection into the generation prompt.
# @pytest.mark.db (needs Postgres): skills/guards CRUD ownership isolation
# (one user's rows never visible to another — same category of test as the existing
# session-isolation tests for uploads), query_logs write-wiring, /api/v1/usage aggregation.

cd src/frontend && npm run test
# New: AppShell nav, DevToolsDock resize/collapse/tab-switch, SkillsPage/GuardsPage CRUD
# forms, UsagePage rendering against a mocked /api/v1/usage response.
```
