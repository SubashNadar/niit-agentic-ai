# ResearchHub — Requirements Gap Analysis & Implementation Checklist

**Date:** 2026-09-04
**Source of truth compared against:** `docs/requirements/README.md` (original problem
statement) vs. the actual codebase as of this commit. See `HANDOVER.md` for the fuller
narrative and `docs/architecture/STRATEGY.md` for *why* each implemented choice was made.

This file has two parts:
1. A requirement-by-requirement comparison (what the README asked for vs. what exists).
2. A flat, ordered checklist of everything still pending, meant to be worked one item at a
   time — check items off as they land, and update the "Status" column in part 1 to match.

---

## 1. Deliverable-by-deliverable comparison

### 1️⃣ Functional RAG System

| Requirement | Status | Notes |
|---|---|---|
| Academic paper ingestion pipeline | ✅ Done for MVP (2026-09-04) | GROBID structural parsing (title/authors/sections/bibliography) is now real and wired in as the primary parser (`app/services/ingestion/grobid_client.py`) when `GROBID_URL` is configured, falling back automatically to the PyMuPDF + pdfplumber → chunk → embed path (`upload_pipeline.py`) otherwise. Tables are handled via pdfplumber either way; equations/figures remain unextracted (Nougat, documented Phase 2). |
| Natural language research interface | ✅ Done | `/ask` streaming chat UI (`src/frontend/components/ChatWorkspace.tsx`), conversational follow-ups, session history, visible pipeline trace. |
| Intelligent query routing (RAG/SQL/Hybrid) | ✅ Done | Regex Stage 1 (`heuristics.py`) → LLM/offline classifier Stage 2 (`classifier.py`) → confidence gate (`router.py`). RAG, SQL, HYBRID, CLARIFY all implemented and tested. |
| Structured metadata integration | ✅ Done | Postgres schema mirrors `docs/requirements/sample_database_schema.sql` exactly; SQL route answers authors/year/venue/citation-count questions from it. |
| External academic API integration (MCP) | ✅ Done (2026-09-05) | `app/services/integrations/mcp_client.py` calls the real Semantic Scholar Graph API (paper lookup by DOI/arXiv ID) when `MCP_SERVER_URL` is configured, offline-safe (returns `None`, never raises) when unconfigured, the paper has no DOI/arXiv ID, or the call fails. Wired into `GET /api/v1/papers/{paper_id}` as an optional `external_metadata` field (live citation/reference count). Verified against the live API (real Semantic Scholar ID + citation count for "Attention Is All You Need"), not just mocked. Not a real MCP-protocol client (no MCP server exists in this repo's infra) — `call_mcp_tool` keeps the tool-invocation shape so a real transport could sit behind it later; see the module docstring. |

### 2️⃣ Safety & Quality

| Requirement | Status | Notes |
|---|---|---|
| Citation guardrails | ✅ Done | Real LLM-judge entailment check via Azure OpenAI when configured, deterministic token-overlap fallback otherwise (`app/services/guardrails/citation_grounding.py`, upgraded 2026-09-04). Plus hallucinated-source, numeric-fidelity, schema, and relevance-floor guardrails, all unconditional per constitution.md Principle II. |
| Source attribution | ✅ Done | Every RAG/HYBRID answer carries `citations[]` + `sources[]` with per-chunk scores, rendered live in the chat UI. |

### 3️⃣ Performance Evaluation

| Requirement | Status | Notes |
|---|---|---|
| Accuracy and latency benchmarks | ✅ Done (2026-09-05) | Custom eval harness (`app/eval/`, `scripts/run_eval.py`) scores routing accuracy, SQL-answer correctness, retrieval top-1 accuracy/MRR, all three claim-level guardrails' catch-rate/false-positive-rate, per-request latency against STRATEGY.md §6's 3–8s SLO, and LLM-judged cross-paper reasoning quality — against the seeded corpus. Gated as real tests (`tests/backend/test_eval_harness.py` + `tests/backend/integration/test_eval_harness_e2e.py`). |
| Query routing effectiveness analysis | ✅ Done (2026-09-04) | `evaluate_routing` in the harness above reports an aggregate routing-accuracy % over 14 labeled cases (100% on the current pipeline), split by Stage-1-regex-guaranteed vs. offline-classifier-dependent cases. |

### 4️⃣ Human Handoff

| Requirement | Status | Notes |
|---|---|---|
| Context transfer for expert reviews | ✅ Done (2026-09-04) | Escalation data model + API (`app/routers/escalations.py`: list, detail, claim, resolve) populated automatically on guardrail failure/low confidence. Reviewer UI at `/escalations` (list, filterable by status) and `/escalations/[id]` (full packet + claim/resolve actions) in the frontend. Notification via a Slack Incoming Webhook (`app/services/integrations/notifications.py`, `SLACK_ESCALATION_WEBHOOK_URL`) — optional/offline-safe like every other integration, fires on escalation creation, never raises on delivery failure. Still `[]`/unbuilt: `suggested_reviewer_expertise` has no populating logic. This notification path is a plain webhook, not MCP — see STRATEGY.md §7 discussion; the MCP client itself is now real too (2026-09-05), targeting Semantic Scholar for citation-graph lookups, see the row above. |

### 5️⃣ Documentation

| Requirement | Status | Notes |
|---|---|---|
| Architecture diagram | ⚠️ Partial | `STRATEGY.md` is a thorough written decision record; no actual diagram image/mermaid chart exists. |
| Query routing logic | ✅ Done | STRATEGY.md §4, matches the code exactly. |
| API documentation | ⚠️ Partial | FastAPI auto-generates OpenAPI/Swagger at `/docs`; no separate hand-written API reference doc. |
| Deployment guide | ✅ Done | `render.yaml` + CLAUDE.md's Deploy section. |

## 2. Stack deviations from the README (documented decisions, not oversights — except where flagged)

| README suggested | Actually built | Flag |
|---|---|---|
| **LlamaIndex** as core framework | `llama-index-core` is a listed dependency in `pyproject.toml` but is **never imported anywhere** in `app/`. The entire pipeline (chunking, retrieval, RRF fusion, routing) is hand-rolled. | 🚩 Real gap — the README's headline framework choice isn't reflected in the code. Needs an explicit decision: migrate in, or drop the dependency and document why. |
| `anthropic` + `openai` APIs | Only **Azure OpenAI** is wired in (chat + embeddings, one resource, per STRATEGY.md). No Anthropic/Claude integration exists. | Documented in STRATEGY.md — intentional, not a gap to fix unless requirements change. |
| `guardrails-ai` | Dropped — native build deps didn't install cleanly. Replaced with plain Pydantic validation. | Documented in CLAUDE.md/HANDOVER.md. |
| `langfuse` / `ragas` | Not integrated. | Tracked in checklist below. |
| SPECTER2 embedding model | Not integrated — real path uses Azure OpenAI `text-embedding-3-small`; offline fallback is a hashed pseudo-embedding. | Tracked in checklist below. |

---

## 3. Implementation checklist

Ordered roughly by how visible/impactful each gap is against the original problem
statement. Work top to bottom, or reorder as priorities change — this list is meant to be
edited as we go. Each item includes a rough scope note so picking one up doesn't require
re-deriving context.

### High priority — directly named in README deliverables

- [x] **Formal performance evaluation harness** (2026-09-04) — `app/eval/dataset.py` +
  `app/eval/harness.py`, run via `scripts/run_eval.py` or as regression-gated tests
  (`tests/backend/test_eval_harness.py`, `tests/backend/integration/test_eval_harness_e2e.py`).
  Custom/dependency-light rather than ragas/langfuse themselves (documented in
  `app/eval/__init__.py` — same rationale as the `guardrails-ai` swap) — scores the same
  three things STRATEGY.md names: routing accuracy, retrieval accuracy (top-1 + MRR), and
  citation/guardrail correctness (catch-rate + false-positive-rate per guardrail). Not yet
  covered: latency SLOs, and cross-paper reasoning quality has no automated score (would
  need an LLM-judge rubric over free-text answers, not just route/citation correctness).

  **Discovered while building this**: `resolve_sql_answer` in
  `app/services/retrieval/sql_retriever.py` has an unreachable branch — its `"how many
  papers cite <title>"` regex match can never fire, because the earlier `if "how many
  papers" in q:` check (a plain substring test, not anchored) matches first for any query
  containing that substring, including ones ending in "cite X". A query like "How many
  papers cite Attention Is All You Need?" silently returns the total corpus count instead
  of the citing-paper count. Small, well-scoped bug fix — not done as part of this item
  since it's outside "build the eval harness," but worth an explicit pass.

- [x] **MCP client — real external academic API integration** (2026-09-05). Decision:
  Semantic Scholar's public Graph API directly (not a real MCP-protocol server — none
  exists in this repo's infra; escalation notification, STRATEGY.md §7's other named use
  case, was already built separately via a plain Slack webhook). `call_mcp_tool(tool_name,
  arguments, settings)` supports `lookup_paper` and `get_citation_graph`; the offline-safe
  public entry point `fetch_external_paper_metadata(paper, settings)` returns `None`
  (never raises) when `MCP_SERVER_URL` is unset, the paper has neither a DOI nor an
  arXiv ID, or the call fails (network/timeout/rate-limit/malformed response) — same
  dual-path shape as GROBID/reranker/citation-grounding. New `Settings` fields:
  `mcp_server_url` (repurposed from the unused Phase-2 placeholder), `mcp_api_key`
  (optional, raises Semantic Scholar's unauthenticated rate limit), `mcp_timeout_seconds`.
  Wired into `GET /api/v1/papers/{paper_id}` as an optional `external_metadata` field
  (`semantic_scholar_id`, `citation_count`, `reference_count`, `url`) — omitted entirely
  rather than null-filled when unavailable. Not wired into the papers *list* endpoint
  (would mean one external call per row per page load) or into ingestion/escalations —
  those remain unbuilt, not in scope for this pass.
  Tests: `tests/backend/test_mcp_client.py` (11 DB-free cases, mocked httpx —
  unconfigured, unknown-tool, DOI/arXiv URL construction, DOI-then-arXiv fallback when
  DOI 404s, arXiv-prefix double-stripping, HTTP-error and malformed-response fallback)
  and two additions to `tests/backend/integration/test_papers_sql_routes.py`
  (`@pytest.mark.db`: omitted by default in the unconfigured test env; present when
  `fetch_external_paper_metadata` is monkeypatched). Full suite: 133 passed, ruff clean.
  Verified against the live Semantic Scholar API (not just mocked), which also surfaced
  and fixed two real bugs before this shipped: (1) this repo's seeded corpus pairs every
  paper with a synthetic placeholder DOI (`10.5555/...`) alongside a *real* arXiv ID, so
  DOI-only lookup would 404 on the entire seeded corpus — `fetch_external_paper_metadata`
  now tries DOI then arXiv, not just the first identifier present; (2) `arxiv_id` is
  stored pre-prefixed in that same seed data (`"arXiv:1706.03762"`, not
  `"1706.03762"`), which would have produced a broken double-prefixed
  `"ARXIV:arXiv:1706.03762"` — now stripped before use. A direct call for
  arXiv:1706.03762 ("Attention Is All You Need") returned its real Semantic Scholar ID
  and citation count before this sandbox's shared IP hit Semantic Scholar's
  unauthenticated rate limit on subsequent calls; that rate-limited case was also
  observed live and confirmed the fallback path degrades to `None` without raising,
  exactly as designed.

- [x] **Human-handoff reviewer UI + notification** (2026-09-04). Backend:
  `GET /api/v1/escalations/{id}` (detail), `POST /{id}/claim` (pending → in_review,
  409 if not pending), extended `POST /{id}/resolve` to accept
  `{resolution_answer, resolution_notes}` and reject an already-resolved escalation
  (409) — plus the two new `Escalation` columns behind migration
  `0005_escalation_resolution`. Notification: `app/services/integrations/notifications.py`
  posts to a Slack Incoming Webhook (`SLACK_ESCALATION_WEBHOOK_URL`, optional/offline-safe,
  swallows delivery failures) from both the streaming and non-streaming escalation-creation
  sites. Frontend: `/escalations` (status-tabbed list) and `/escalations/[id]` (full packet,
  claim button, resolve form) under the existing `AuthGate`, added to `AppHeader` nav.
  Tests: `tests/backend/test_notifications.py`,
  `tests/backend/integration/test_escalations_router.py`. Full backend suite: 106 passed.
  Frontend: `tsc --noEmit` clean, `eslint` clean, existing 24 tests still pass. Verified
  live against the running dev servers (not just tests): inserted real escalation rows,
  exercised list → claim → resolve via curl against the reloaded backend, confirmed both
  new frontend routes render (HTTP 200). Not verified in an actual browser click-through —
  `/escalations` sits behind the same Auth0 `AuthGate` as `/papers`/`/ask`, and this
  environment has no browser/Auth0 login available to drive that interactively.
  Not done: `suggested_reviewer_expertise` still has no populating logic (unchanged, was
  already `[]` before this).

- [x] **GROBID structural PDF parsing** (2026-09-04). `grobid_client.py` now POSTs to a
  running GROBID instance and parses its TEI response into STRATEGY.md §1's unified
  document schema (title, authors/affiliations, venue, year, abstract, ordered section
  tree, raw bibliography). `upload_pipeline.py` tries it first whenever the new
  `GROBID_URL`/`GROBID_TIMEOUT_SECONDS` settings are configured (optional/offline-safe,
  same as every other integration), falling back to the existing PyMuPDF/pdfplumber path
  unconditionally on any failure (unconfigured, unreachable, malformed TEI, or no usable
  content) — mirrors the reranker/citation-grounding fallback pattern. A GROBID success
  now produces genuine `section_title`/`section_type`-tagged chunks
  (`chunk_grobid_document` in `chunking.py`) instead of the fallback path's untitled
  paragraph windows, and populates `Paper.title/abstract/publication_venue/
  publication_year` plus `Author`/`PaperAuthor` rows (best-effort — a metadata failure
  never fails an upload whose chunks already parsed). Table extraction is unchanged
  (pdfplumber, always run independently of the text path). `docker-compose.yml`'s
  `ingestion`-profile `grobid` service is unchanged and still not started by default;
  the backend now forwards `GROBID_URL` to it for anyone who opts in.
  Still not built (documented as Phase 2 in `grobid_client.py`): equations (Nougat), and
  persisting the parsed bibliography into a `Citation`/entity-resolved graph for a given
  upload's *cited* works — `references` is parsed and returned but nothing downstream
  consumes it yet.
  Tests: `tests/backend/test_grobid_client.py` (DB-free TEI parsing + HTTP wrapper),
  `tests/backend/test_chunking_grobid.py` (DB-free section-tagged chunking),
  `tests/backend/integration/test_upload_pipeline_grobid.py` (`@pytest.mark.db`:
  GROBID-success, GROBID-failure-falls-back, GROBID-unconfigured-skips-fallback, against
  a real DB via `process_upload` directly). Full suite: 120 passed, ruff clean. Not
  verified against a real running GROBID container in this environment (the
  `lfoppiano/grobid` image wasn't pulled — several GB); all three code paths are covered
  by monkeypatching `parse_pdf_via_grobid` at the boundary instead, with the TEI-parsing
  logic itself tested against a realistic synthetic TEI document.

- [x] **Extend the eval harness: latency SLOs + cross-paper reasoning quality**
  (2026-09-05). Two new scorers in `app/eval/harness.py`:
  `evaluate_latency` times the real `/api/v1/query` endpoint (via `query_fn`, same
  pattern as `evaluate_sql_answers`/`evaluate_retrieval`) across one query per route
  family (`dataset.LATENCY_CASES`: SQL/RAG/HYBRID) against STRATEGY.md §6's stated
  3–8s full-pipeline budget (default `slo_seconds=8.0`), reporting p50/p95/max and a
  within-SLO rate. `evaluate_cross_paper_reasoning` is the harness's last named gap: a
  real LLM-judge rubric score for genuine multi-paper synthesis, not just
  route/citation correctness. Each of `dataset.CROSS_PAPER_REASONING_CASES`'s 2 cases
  names 2 source-paper-specific facts a good answer must engage with; a single batched
  Azure OpenAI judge call (`_llm_judge_cross_paper_scores`, mirroring
  `citation_grounding._llm_judge_verdicts`'s call shape) scores whether each was
  addressed, and a case "passes" only at full rubric coverage (catches an answer that
  engages with just one of the two named papers). Every case is skipped, not failed,
  whenever the response wasn't a genuine `full_ai` answer or the judge call itself
  fails — `skip_reason` (`"not_full_ai"` vs `"judge_call_failed"`) distinguishes the
  two in the report, since they were briefly conflated during this feature's own
  live testing (see below) until `actual_answer` was inspected directly.
  `scripts/run_eval.py` now also overrides `resolve_ai_permission` to `True` when
  Azure OpenAI is configured — without it, this repo's own dev environment (which has
  *both* Azure and Auth0 configured) would silently score every case against the
  offline fallback via the unrelated cost-control gate, and cross-paper reasoning
  would always report "skipped" despite real credentials being available; this also
  fixes the same latent gap for the pre-existing SQL/retrieval scorers, which happened
  to not care because neither depends on `answer_mode`.
  **Two real bugs found and fixed via live testing against this environment's actual
  Azure deployment, not just mocks:** (1) the new judge call initially copied
  `citation_grounding.py`'s `temperature=0` — this environment's chat deployment (a
  newer reasoning-style model) rejects any `temperature` but its default with a 400
  `unsupported_value` error, so every real judge call failed silently and the metric
  always showed "skipped" instead of ever actually scoring anything; (2)
  `citation_grounding.py`'s own real LLM-judge path had the *identical* `temperature=0`
  bug and has apparently been silently falling back to its offline token-overlap check
  on every real invocation in this environment — never actually exercising "the most
  important guardrail"'s real path despite `settings.has_azure_openai` being true. Both
  fixed by dropping the `temperature` override entirely (verified both paths now
  return real, correctly-parsed judgments against the live API). Tests:
  `tests/backend/test_eval_harness.py` (10 new/existing DB-free cases covering both new
  scorers, including monkeypatched judge-success and judge-failure paths mirroring
  `test_guardrails_citation_grounding.py`'s established pattern) and two additions to
  `tests/backend/integration/test_eval_harness_e2e.py` (`@pytest.mark.db`: real latency
  against the seeded corpus; deterministic "always skipped via a plain unauthenticated
  TestClient" for cross-paper reasoning, true regardless of whether Azure is configured
  in the test environment). Full suite: 140 passed, ruff clean. Verified against the
  live API end-to-end via `scripts/run_eval.py`: latency genuinely breached the 8s SLO
  once (9.39s on a real RAG generation call — a real finding, not a bug, left as-is);
  cross-paper reasoning correctly scored one case at 100% coverage and one at 50% (the
  model honestly reported that FlashAttention's specific memory technique isn't
  described in its seeded abstract chunk, so it couldn't fully compare it against
  linear attention's — also a real finding about the seeded corpus's abstract-only
  depth, not a bug).

- [x] **Fix the "how many papers cite X" dead-branch bug** (2026-09-04, discovered
  building the eval harness — see the note above). The "how many papers cite `<title>`"
  pattern in `resolve_sql_answer` (`app/services/retrieval/sql_retriever.py`) is now
  checked before the general `if "how many papers" in q:` substring test, so it's no
  longer shadowed. Regression test:
  `tests/backend/integration/test_query_hybrid_flow.py::test_sql_route_counts_papers_citing_a_title`
  (asserts 5, the seeded citing-paper count for "Attention Is All You Need", not the
  total corpus count of 6). Full suite: 99 passed.

### Medium priority — stack-accuracy and documentation gaps

- [ ] **Resolve the LlamaIndex gap**
  Decide: (a) migrate the hand-rolled pipeline pieces (chunking, retrieval fusion) onto
  LlamaIndex primitives to match the README's named framework, or (b) drop `llama-index-core`
  from `pyproject.toml` and document in STRATEGY.md/CLAUDE.md why a hand-rolled pipeline was
  chosen instead (matching how the `guardrails-ai` drop was documented). This needs a
  decision before either path is implemented — it's an architecture call, not a small fix.

- [ ] **Architecture diagram**
  Turn STRATEGY.md's decision record into an actual diagram (mermaid in-repo is enough —
  doesn't need to be a separate rendered image) covering ingestion → routing → retrieval →
  guardrails → streaming.

- [ ] **Hand-written API reference doc**
  Supplement the auto-generated `/docs` Swagger UI with a short markdown reference
  (request/response shapes, auth header, SSE event contract) — useful for anyone
  integrating without running the server.

### Lower priority — optional production hardening (from HANDOVER.md, no deadline)

- [ ] **SPECTER2 embeddings** — replace/augment Azure OpenAI embeddings with a model
  trained on the academic-citation graph specifically (STRATEGY.md §0 names it as the
  intended primary embedding model).
- [ ] **Real Celery/RQ durable upload worker** — `app/services/ingestion/queue.py` already
  has the swap-in seam (`background`/`inline` modes); add a real durable backend behind it.
- [ ] **Self-hosted `bge-reranker`** — swap out the current offline-lexical/Cohere-API
  reranker (`app/services/retrieval/reranker.py`) for a self-hosted cross-encoder model.
- [ ] **Cloud paper storage** — uploads are currently local/session-scoped with a 24h
  expiry; no persistent cloud storage (S3/GCS) integration exists.
- [ ] **Deployment observability** — no metrics/tracing/alerting wired into the Render
  deployment beyond basic logging.

---

## 4. Already done — not pending (for reference, don't re-build)

- Hybrid dense+sparse+RRF retrieval, with optional model-backed rerank
- Two-stage query routing with confidence-gated CLARIFY
- All 5 guardrails (schema, hallucinated-source, numeric-fidelity, relevance-floor,
  citation-grounding) — citation-grounding upgraded to real LLM-judge entailment
  2026-09-04. Relevance-floor additionally hardened 2026-09-04 (found live in a demo):
  it now requires minimum *absolute* query/content overlap, not just a relative
  RRF/rerank score — previously an off-topic question against a small candidate set
  (e.g. one uploaded paper) could score a "perfect" relative match and get a confidently
  wrong answer instead of an honest "no relevant content" response. Also surfaced but not
  yet fixed: the routing layer's `allow_low_confidence_rag` override (used when a session
  has ready uploads) can't distinguish "vague question about my upload" from "unrelated
  small talk" — both hit the offline classifier's same zero-signal bucket. The relevance
  floor fix above prevents the wrong-answer symptom, but the route badge can still say
  `RAG` instead of `CLARIFY` for a clearly off-topic question when uploads exist; tightening
  that override is a smaller follow-up, not done here.
- SSE streaming query pipeline with typed events, locked contract test
- Session-scoped PDF upload pipeline (parse/chunk/embed), with session isolation enforced
  at every read/write
- Auth0 access-tier cost-control gate (fails open in both directions), protected frontend
  routes
- Papers browse/detail API + UI with citation graph
- Escalation data model + list/detail/claim/resolve API, reviewer UI (`/escalations`,
  `/escalations/[id]`), and Slack webhook notification on creation — 2026-09-04
- Real, token-based context-budget meter in the chat UI
- Multi-turn conversation context threaded through routing/retrieval/generation
- Custom performance-evaluation harness (`app/eval/`) scoring routing accuracy,
  SQL-answer correctness, retrieval top-1 accuracy/MRR, guardrail catch/false-positive
  rates, per-request latency against STRATEGY.md §6's SLO, and (2026-09-05) LLM-judged
  cross-paper reasoning quality — regression-gated by `tests/backend/test_eval_harness.py`
  and `tests/backend/integration/test_eval_harness_e2e.py`, human-readable via
  `scripts/run_eval.py`
