# MCP Integration Checklist — replacing the Anthropic/OpenAI-key framing

**Owners**: Subash, Bhargav
**Status**: Not started — planning checklist only, no code changes made yet.

## Why this exists

`docs/requirements/README.md`'s env-var table lists `ANTHROPIC_API_KEY`/`OPENAI_API_KEY`,
but ResearchHub was actually built on **Azure OpenAI** only — those two keys are unused
and the README is wrong. Separately, the README's "External Integrations — Academic APIs
via Model Context Protocol (MCP)" deliverable was never built:
`src/backend/app/services/integrations/mcp_client.py` is a loud, unwired
`NotImplementedError` stub (Constitution Principle IV), and `llama-index-core` sits in
`pyproject.toml` unused (found during `/speckit-analyze`, 2026-09-03).

The reference pattern to follow is the sibling project
`C:\Users\subash\niit-agentic-ai-course-3\s8-integrate-external-systems-with-mcp`
(Product Review Sentiment Analysis with MCP Integration): it uses **Azure OpenAI as the
LLM** (`llama-index-llms-azure-openai`) to drive a **ReActAgent** that dynamically loads
tools from a **remote MCP server** via `llama-index-tools-mcp`
(`BasicMCPClient` + `McpToolSpec`) — no Anthropic or OpenAI-direct key anywhere. That's
the exact shape to replicate here: Azure OpenAI stays the LLM (already true in
ResearchHub — nothing changes there), and the new piece is wiring a real MCP client the
same way, targeting STRATEGY.md §7's already-identified use case (escalation
notification — e.g. a Slack-webhook MCP tool — and/or external academic citation-graph
lookups).

**This is a genuine scope change**, same category as specs 002 and 003 — Principle IV
explicitly requires a documented constitution amendment before `mcp_client.py` can be
wired into any live route (T002 below). Do not skip that step.

**Before Phase 2 starts**: run `/speckit-specify` to backfill a proper
`specs/004-mcp-academic-integration/spec.md` (and `/speckit-plan` → `/speckit-tasks`)
so this feature gets the same spec-driven trail 002/003 have — this checklist is enough
to divide work and start Phase 0/1 now, but shouldn't replace the formal spec once
someone starts writing real code.

## Open decision (blocks Phase 3) — owner: Subash

**T000** — Decide the actual external MCP server target for the real integration:
(a) a Slack-webhook-style MCP server for escalation notifications (STRATEGY.md §7's
primary suggestion), (b) an academic-API MCP server (e.g. Semantic Scholar/arXiv, for
live citation-graph lookups — the README's original ask), or (c) both, phased. The s8
project's `HF_MCP_URL`/`HF_TOKEN` pattern is the template either way — whichever server
is chosen, its URL/token follow the same `MCP_SERVER_URL` (already in `app/config.py`)
+ one new token env var shape.

---

## Phase 0 — Documentation correction (no code, quick win)

| ID | Task | File | Owner |
|----|------|------|-------|
| T001 | Remove `ANTHROPIC_API_KEY`/`OPENAI_API_KEY` from the env-var table; replace with `AZURE_OPENAI_*` (already accurate elsewhere in the doc) + the new MCP env vars from T000/T005 | `docs/requirements/README.md` | Bhargav |

## Phase 1 — Setup

| ID | Task | File | Owner |
|----|------|------|-------|
| T002 | Write the constitution amendment (v1.3.0) graduating MCP client from Phase-2 stub to MVP-real, scoped to whichever target T000 picks — follow the exact amendment pattern used for v1.1.0/v1.2.0 (rationale, Principle IV reword, amendment-history entry) | `.specify/memory/constitution.md` | Subash |
| T003 | Add `llama-index-tools-mcp` and `llama-index-llms-azure-openai` (if not already effectively covered by the existing Azure OpenAI client) to backend dependencies; confirm `llama-index-core` (already present but unused) is the compatible version | `src/backend/pyproject.toml` | Bhargav |
| T004 [P] | Add the MCP server auth token env var (name depends on T000's chosen server, e.g. `MCP_SERVER_TOKEN`) to `Settings`, following the exact optional/offline-safe pattern `AUTH0_DOMAIN` uses — missing token must never crash startup | `src/backend/app/config.py` | Bhargav |
| T005 [P] | Document the new env var(s) with the same offline-safe comment style as the Auth0 block | `src/backend/.env.example` | Bhargav |

## Phase 2 — Foundational: MCP service layer (mirrors s8 Tasks 1–2)

| ID | Task | File | Owner |
|----|------|------|-------|
| T006 | Implement real `call_mcp_tool()` init/connection logic: load `settings.mcp_server_url` + the new token, validate presence (raise a clear error if the server URL is set but the token isn't, mirroring s8's `HuggingFaceMCPService.__init__`), build a `BasicMCPClient` | `src/backend/app/services/integrations/mcp_client.py` | Bhargav |
| T007 | Implement tool loading: wrap the `BasicMCPClient` in `McpToolSpec`, retrieve available tools asynchronously (s8's `load_tools()`), return them as LlamaIndex `BaseTool` instances | `src/backend/app/services/integrations/mcp_client.py` | Bhargav |
| T008 [P] | DB-free unit tests: missing-token error path, tool-loading against a mocked MCP client (no real network calls) | `tests/backend/test_mcp_client.py` (new) | Bhargav |

**Checkpoint**: `mcp_client.py` can connect to a real MCP server and list its tools in isolation — nothing wired into the app yet, so this stays constitution-compliant mid-flight (loud stub → real module, not yet a live route).

## Phase 3 — Agent orchestration + escalation wiring (mirrors s8 Tasks 3, 8, 9)

**Depends on T000's decision.**

| ID | Task | File | Owner |
|----|------|------|-------|
| T009 | Create a `ReActAgent` factory: Azure OpenAI LLM (reuse the existing client config from `llm_client.py` — no new provider) + the MCP tools from T007 (s8's `create_agent()`) | `src/backend/app/services/integrations/mcp_agent.py` (new) | Subash |
| T010 | Wire the agent into the escalation path: when `pipeline_result.escalate` fires (`stream_query.py`'s existing `_create_escalation()`), invoke the MCP-backed agent to notify (e.g. post to the Slack-webhook tool) instead of only writing the `escalations` row | `src/backend/app/services/streaming/stream_query.py` | Subash |
| T011 | Ensure the escalation path degrades gracefully if the MCP server is unreachable/unconfigured — same fail-open spirit as Principle VII (a broken notification must never fail the underlying escalation write or the user's response) | `src/backend/app/services/streaming/stream_query.py` | Bhargav |

## Phase 4 — Testing

| ID | Task | File | Owner |
|----|------|------|-------|
| T012 | Integration test: escalation trigger → mocked MCP agent invocation happens; assert it never raises past the escalation write even when the mock raises | `tests/backend/integration/test_mcp_escalation.py` (new) | Subash |
| T013 | Confirm `uv run pytest` (DB-free + `@pytest.mark.db`) and `uv run ruff check .` stay green | — | Subash |

## Phase 5 — Polish

| ID | Task | File | Owner |
|----|------|------|-------|
| T014 | Update `CLAUDE.md`'s MVP-real vs Phase-2-stub line to reflect MCP client's graduation, matching the v1.1.0/v1.2.0 precedent | `CLAUDE.md` | Subash |
| T015 | Backfill `specs/004-mcp-academic-integration/` (spec.md/plan.md/tasks.md) via `/speckit-specify` + `/speckit-plan` + `/speckit-tasks`, referencing this checklist as the source | `specs/004-mcp-academic-integration/` | Subash |

---

## Suggested split (even, 8 tasks each)

- **Subash**: T000 (decision), T002 (constitution), T009, T010, T012, T013, T014, T015 — the decision, the constitution amendment, the agent/escalation wiring, and verifying/testing that wiring end-to-end.
- **Bhargav**: T001, T003, T004, T005, T006, T007, T008, T011 — the docs fix, dependency/env setup, and the MCP client service layer itself plus its own unit tests.

Adjust freely — the phase dependencies (Setup → Foundational → Orchestration → Testing → Polish) matter more than who does what.
