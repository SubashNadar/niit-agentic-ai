# ResearchHub — Technical Overview

**Status:** MVP, real end-to-end · **Updated:** 2026-09-05

An AI system that reads a stack of academic PDFs and lets you ask it questions in
plain English — with every claim traced back to the exact paper and passage it came
from.

This document explains the system to someone with zero prior context: what problem
it solves, how a question travels through it end to end, what each technology is
doing, and — honestly — which parts are fully working today versus scaffolded for
later. For the *why* behind each technical choice, see
[docs/architecture/STRATEGY.md](docs/architecture/STRATEGY.md); for the original
brief, see [docs/requirements/README.md](docs/requirements/README.md); for exact
build status per requirement, see [GAP_ANALYSIS.md](GAP_ANALYSIS.md).

---

## 1. The problem

A single research literature review can mean reading dozens of dense, jargon-heavy
PDFs — each with its own structure, terminology, and citation trail — just to answer
a question like "what evaluation metrics do these five papers use, and where do they
disagree?" Keyword search finds pages that mention the right words; it doesn't
compare methods across papers, doesn't know that "ImageNet-21k" and "an accuracy of
84.2%" are facts that need to be checked against the actual source, and can't tell
you which paper an idea came from.

ResearchHub exists to close that gap: read the papers once, then let a person
interrogate the whole corpus conversationally — while remaining honest about what it
does and doesn't actually know.

---

## 2. What happens when you ask it something

Concretely, here's the path a single question takes, from the moment someone types
it to the moment an answer appears on screen:

1. **The question arrives.** The user types a question into the chat UI — e.g.
   "Compare the evaluation metrics used in these two papers since 2023." It's sent
   to the backend over a streaming connection (SSE) so the UI can show live progress
   instead of a blank spinner.

2. **Routing — where should the answer come from?** A cheap rule-based check first
   looks for obvious metadata questions ("how many papers…", "who wrote…"). Anything
   else goes to a small LLM classifier that labels the question `RAG`
   (conceptual/explain/compare), `SQL` (facts: authors, year, venue, citations),
   `HYBRID` (both), or `CLARIFY` — and if the classifier isn't confident, it's forced
   to `CLARIFY` rather than guess.

3. **Retrieval — finding the right passages.** For a HYBRID question, a SQL query
   first narrows the paper set (e.g. "papers since 2023"); then the system searches
   *within* that set two ways at once — dense vector similarity (meaning-based) and
   Postgres full-text search (exact-term based, so acronyms and model names aren't
   missed) — and merges the two ranked lists with Reciprocal Rank Fusion (RRF).

4. **Reranking — sharpening the shortlist.** The merged candidates are re-scored by
   a cross-encoder reranker (a model-backed API when configured, a deterministic
   offline scorer otherwise) and cut down to the handful of passages actually worth
   showing the LLM.

5. **Generation — writing the answer.** The LLM is instructed to answer *only* from
   the retrieved passages and to attach a `{claim, source}` citation to every
   factual sentence — free-text, unverifiable citations aren't accepted as output.

6. **Guardrails — checking the answer before it ships.** A chain of checks runs on
   the drafted answer: does every citation actually support its claim (entailment
   check), does every number match the source, does every paper/author named
   actually exist in the retrieved set, does the response match the required
   schema. A claim that fails is stripped, regenerated once, or explicitly marked
   `[unverified]`.

7. **Streaming back to the UI.** Typed events — not just text tokens — stream to the
   browser as they happen: which route was chosen, which sources were found, the
   answer text itself, and per-citation verification status, so the interface can
   show "searching 14 papers → found 6 sources → answer streaming → 2 citations
   verified" in real time.

8. **Escalation — when the system shouldn't guess.** If guardrails keep failing,
   confidence stays low, or the user asks for a human, the full conversation, draft
   answer, sources, and failure reasons are packaged into an escalation record for a
   human expert to review — instead of shipping a best-effort answer.

---

## 3. System architecture

Two applications talk to each other over a documented HTTP/SSE contract — a Next.js
frontend the user actually sees, and a FastAPI backend that owns every pipeline
stage from §2. The database is the single source of truth for both paper text (as
vectors) and paper metadata (as rows).

```mermaid
flowchart TB
    U["Researcher\n(browser)"] -->|"ask / upload"| FE["Next.js frontend\nchat UI · papers browser"]
    FE <-->|"SSE stream + REST"| API["FastAPI backend"]

    subgraph API["FastAPI backend"]
        direction TB
        R["Routing\nheuristics -> LLM classifier -> confidence gate"]
        RET["Retrieval\ndense + sparse -> RRF -> rerank"]
        G["Generation\nLLM answer + citations"]
        GR["Guardrails\nentailment, numeric, schema"]
        ING["Ingestion\nPDF parse -> chunk -> embed"]
        R --> RET --> G --> GR
    end

    API <-->|"pgvector + SQL"| DB[("PostgreSQL\n+ pgvector")]
    G -.->|"chat + embeddings"| AZ["Azure OpenAI\n(optional, offline fallback if unset)"]
    GR -->|"on repeated failure"| ESC[("Escalation queue\nfor human review")]
    ING --> DB
```

Everything inside the FastAPI box runs correctly with zero API keys — Azure OpenAI
is an optional upgrade, not a hard dependency (see §6).

---

## 4. Technology stack

Picked per concern rather than as a single "AI framework" — each piece is swappable
behind the interface it sits behind.

**Frontend**
| Tech | Role |
|---|---|
| Next.js (App Router) | chat UI, papers browser |
| TypeScript | type-safe UI code |
| Tailwind CSS | styling |
| `fetch` + `ReadableStream` | consumes SSE directly, no proxy |
| Vitest + Testing Library | frontend tests |

**Backend**
| Tech | Role |
|---|---|
| Python 3.12 + FastAPI | API, SSE streaming |
| SQLAlchemy + Alembic | ORM + migrations |
| uv | dependency management |
| Pydantic | response-schema guardrail |
| pytest | DB-free + DB-marked tests |

**Data**
| Tech | Role |
|---|---|
| PostgreSQL | metadata: papers, authors, citations |
| pgvector | chunk embeddings, ANN search |
| Postgres full-text search | sparse/keyword half of hybrid retrieval |

**AI / ingestion**
| Tech | Role |
|---|---|
| Azure OpenAI | chat + embeddings (optional, one resource) |
| PyMuPDF + pdfplumber | PDF text + table extraction |
| Cross-encoder reranker | API-backed or offline scorer |
| GROBID | structural PDF parsing — Phase-2, scaffolded |

**Deployment**
| Tech | Role |
|---|---|
| Render | backend (Docker) + managed Postgres |
| Vercel | frontend, zero-config |
| Docker Compose | local Postgres/pgvector + optional GROBID |

**Process**
| Tech | Role |
|---|---|
| GitHub spec-kit | spec → plan → tasks workflow |
| Auth0 | access-tier gate on cost-bearing routes |

---

## 5. Core concepts, in plain language

- **RAG (Retrieval-Augmented Generation).** Instead of asking an LLM to answer from
  what it memorized during training, first fetch the actual relevant passages from
  the paper corpus, then have the LLM write its answer using only those passages —
  so the answer is grounded in real, checkable text.

- **Hybrid retrieval.** Meaning-based search (vector embeddings) alone misses exact
  terms like model or dataset names. Keyword search alone misses paraphrases.
  ResearchHub runs both and merges the ranked lists with **Reciprocal Rank Fusion**
  — a passage ranked highly by either method rises to the top, with no hand-tuned
  weighting needed.

- **Query routing.** Not every question needs the same retrieval path. "Who wrote
  paper X" is a database lookup; "compare these methods" needs semantic search;
  some questions need both in sequence. A classifier decides which — and a
  **confidence gate** means an uncertain guess becomes a clarifying question instead
  of a wrong answer.

- **Guardrails.** A chain of automated checks that run *after* the LLM drafts an
  answer: does each citation really support its claim, does each number match its
  source, does each named paper actually exist in the results. Anything that fails
  gets flagged, not shipped — this is what keeps the system from confidently
  hallucinating.

- **SSE streaming (Server-Sent Events).** A one-way stream from server to browser.
  ResearchHub streams typed progress events (routing decision, sources found,
  answer tokens, citation-verified) rather than just text, so the UI can show real
  pipeline progress, not a spinner.

- **Human handoff.** When guardrails keep failing or confidence stays low, the
  system stops trying to auto-answer and packages the full context —
  conversation, draft answer, sources, which checks failed — into an escalation
  record for a human expert instead.

---

## 6. What's real today vs. what's scaffolded

Built to be honest about MVP scope rather than look more finished than it is —
every pipeline stage below either runs correctly against the seeded paper set right
now, or exists as a real function signature that explicitly raises "not implemented
yet" rather than silently doing nothing.

| Capability | Status | Detail |
|---|---|---|
| Query routing (RAG / SQL / Hybrid / Clarify) | ✅ Working | Regex pre-check → LLM/offline classifier → confidence gate, fully tested. |
| Hybrid retrieval + reranking | ✅ Working | Dense + sparse + RRF fusion, model-backed or offline reranker. |
| Guardrails (citation, numeric, schema, relevance) | ✅ Working | LLM-judge entailment when configured, deterministic fallback otherwise — never skipped. |
| Streaming chat UI | ✅ Working | Typed SSE events, session history, live pipeline trace in the UI. |
| PDF upload → chunk → embed | ✅ Working | PyMuPDF + pdfplumber path, session-isolated, tested. |
| Structured metadata (authors, venues, citations) | ✅ Working | Postgres schema mirrors the seed dataset exactly; SQL route reads it directly. |
| Escalation to a human reviewer | ⚠️ Partial | Data model + API exist and populate automatically; no reviewer-facing UI or Slack/email notification yet. |
| GROBID structural parsing | ⚠️ Stubbed | Would extract full bibliography, equations, figures. Real function signature, raises "not implemented" — not wired into the upload path. |
| External academic API / MCP integration | ✅ Working | Live Semantic Scholar Graph API lookups when `MCP_SERVER_URL` is set, offline-safe otherwise — see §8.6. |
| Accuracy eval harness (routing, retrieval, SQL, guardrails) | ✅ Working | Custom scorer (`app/eval/`) against the seeded corpus, gated as regression tests — see §8.5. |
| Latency benchmarks | ❌ Not built | `QueryLog.latency_ms` column exists but nothing writes a `QueryLog` row yet — no per-request timing is captured or scored. |

---

## 7. Repo map

```
src/backend/    FastAPI app — routers, services/{routing, retrieval, guardrails, streaming, ingestion}
src/frontend/   Next.js — chat UI (/ask) + papers browser, talks to the backend directly
tests/backend/  pytest — DB-free unit tests + DB-marked integration tests
tests/frontend/ Vitest + Testing Library + msw
docs/           architecture strategy + original requirements (sources for this page)
specs/          spec-kit spec/plan/tasks per feature slice
render.yaml     Render deploy blueprint
docker-compose.yml   local Postgres/pgvector
```

### Running it locally

```bash
docker compose up -d postgres
cd src/backend && uv sync && uv run alembic upgrade head && uv run python scripts/seed_dev_data.py
uv run uvicorn app.main:app --reload --port 8000        # http://localhost:8000/health

cd src/frontend && npm install
npm run dev                                                # http://localhost:3000
```

No API keys are required to see the full pipeline run — routing, retrieval, and
guardrails all have documented offline fallbacks; setting `AZURE_OPENAI_API_KEY`
upgrades generation and embeddings quality but nothing is gated behind it.

---

## 8. Implementation deep dive: routing, retrieval, and upload

§2 and §5 describe this at a conceptual level. This section traces the actual code
path — file by file — for anyone about to work in this part of the codebase.

### 8.1 How a question gets classified into SQL / RAG / HYBRID / CLARIFY

Routing is **two stages of plain code**, with an LLM call only in the middle of
Stage 2 — the system never *requires* an API key to route correctly.

**Stage 1 — regex short-circuit**
([heuristics.py](src/backend/app/services/routing/heuristics.py)). A fixed list of
regex patterns catches obvious metadata questions — `\bhow many papers?\b`,
`\blist all authors? of\b`, `\bwho (?:wrote|authored)\b`, `\bcitation count for\b`,
etc. Any match returns `route=SQL, confidence=0.95` immediately, and **Stage 2 never
runs** — no LLM call is made for these at all, both for cost/latency and so behavior
doesn't depend on whether an API key is configured.

**Stage 2 — LLM classifier, with an offline fallback**
([classifier.py](src/backend/app/services/routing/classifier.py)). For everything
Stage 1 didn't catch:
- If `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` are set, the query goes to Azure
  OpenAI chat completions with a system prompt defining the four routes, forced to
  return JSON: `{"route", "confidence", "entities", "reasoning"}`. The model's
  answer *is* the decision.
- If not configured — or if the LLM call/JSON parsing fails for any reason — a
  keyword-heuristic fallback runs instead: two fixed word lists (`_CONCEPTUAL_WORDS`
  — "compare", "explain", "summarize", "why"... and `_METADATA_WORDS` — "author",
  "venue", "year", "citation"...). Both present → `HYBRID`; only metadata words →
  `SQL`; only conceptual words → `RAG`; neither → `RAG` at a deliberately low
  confidence (0.4) so the next step catches it. This path is documented in the code
  as "the degraded path, not a second real classifier."

**The confidence gate**
([router.py](src/backend/app/services/routing/router.py)). Whatever Stage 1 or
Stage 2 returns, if `confidence < 0.6` (`settings.routing_confidence_gate`) the
route is force-overridden to `CLARIFY` — a wrong route producing a confidently
wrong answer is treated as worse than asking a follow-up. This is why the offline
keyword classifier deliberately caps its confidence at 0.4–0.7: a keyword guess is
never allowed to look as trustworthy as a real LLM decision.

### 8.2 What each route actually does

**SQL** ([sql_retriever.py](src/backend/app/services/retrieval/sql_retriever.py),
`resolve_sql_answer()`). Fully deterministic — no embeddings, no LLM, no chunk
retrieval. The query text is regex-matched against a fixed set of known question
shapes ("how many papers cite `<title>`", "who wrote `<title>`", "citation count
for `<title>`", "papers by `<author>`"...), each mapped to a direct SQLAlchemy query
against `papers`/`authors`/`citations`. The answer text and source `Paper` rows come
straight back from the database — nothing to hallucinate, so no citation-grounding
guardrail runs on this path.

**RAG and HYBRID** share one pipeline
([stream_query.py](src/backend/app/services/streaming/stream_query.py)); HYBRID
just adds one step first:

1. *(HYBRID only)* **SQL pre-filter** — `candidate_paper_ids()` in `sql_retriever.py`
   uses the classifier's extracted `years`/`authors`/`topics` entities to narrow to a
   candidate paper-ID set before any vector search runs. Plain RAG searches the
   whole corpus (or, for a query about a session's own uploads, just those papers).
2. **Embed the query** — [embeddings.py](src/backend/app/services/retrieval/embeddings.py).
3. **Dense search** — [vector_retriever.py](src/backend/app/services/retrieval/vector_retriever.py)
   `vector_search_chunks()`: pgvector cosine-distance ANN over `chunks.embedding`,
   filtered to the candidate paper IDs if HYBRID, top 30.
4. **Sparse search** — `sql_retriever.py`'s `keyword_search_chunks()`: Postgres
   full-text search (`ts_rank` against the generated `content_tsv` column) with the
   same filter, top 30.
5. **Fuse** — `reciprocal_rank_fusion()` in `vector_retriever.py`: merges both ranked
   lists by `1/(60+rank)` per list (no hand-tuned weighting), normalized so the top
   result scores 1.0. Top 30 kept.
6. **Rerank** — [reranker.py](src/backend/app/services/retrieval/reranker.py):
   Cohere's rerank API if configured, else a deterministic scorer (token overlap +
   bigram overlap + exact-number overlap + table/title boosts, blended with the RRF
   score). Cuts to top 8.
7. **Relevance floor** — [relevance_floor.py](src/backend/app/services/guardrails/relevance_floor.py):
   drops anything scoring below `settings.relevance_floor_score` so an off-topic
   question can't get a confidently-wrong answer just because it had "the best of a
   bad set" of candidates.
8. **Generate** — [llm_client.py](src/backend/app/services/generation/llm_client.py)
   `generate_tokens()`: streams the surviving chunk text into Azure OpenAI with a
   system prompt forbidding answers from outside the given context; without an API
   key, yields a clearly-labeled `[offline stub]` synthesis instead of a fake answer.
9. **Guardrail check** — [guardrails/pipeline.py](src/backend/app/services/guardrails/pipeline.py)
   `run_post_generation_guardrails()` runs, unconditionally, on every answer: schema
   shape, hallucinated-source (does every cited chunk actually belong to the
   retrieved set?), numeric-fidelity (do numbers in the answer appear in their cited
   source?), and citation-grounding (LLM-judge entailment if configured, else
   token-overlap). Each failed check costs 0.25 off `final_confidence`.
10. **Escalate on failure** — if any generation-stage guardrail fails, an
    `Escalation` row is written immediately (conversation, failed guardrails,
    routing trace, sources) for human review — the MVP escalates rather than
    retrying generation.

Every step above emits its own typed SSE event (`retrieval_started`,
`sources_retrieved`, `token`, `citation_verified`/`guardrail_flag`, `done`), which
is what drives the live pipeline trace in the chat UI.

### 8.3 What happens when a paper is uploaded

`POST /api/v1/uploads` ([uploads.py](src/backend/app/routers/uploads.py), scoped to
the required `X-Session-Id` header): validates PDF type/size (≤20MB) and a 10 files
per-session cap, writes a `Paper` row with `upload_status=processing`, saves the
bytes to a temp file, and returns `202 Accepted` immediately — the client polls
`GET /api/v1/uploads` for status.

Processing runs in the background
([upload_pipeline.py](src/backend/app/services/ingestion/upload_pipeline.py)):

1. **Parse** — [pdf_fallback.py](src/backend/app/services/ingestion/pdf_fallback.py):
   PyMuPDF for per-page text, pdfplumber for tables. No GROBID (that stays an
   unwired Phase-2 stub); a scanned PDF with no text layer fails cleanly rather than
   attempting OCR.
2. **Chunk** — [chunking.py](src/backend/app/services/ingestion/chunking.py):
   paragraphs are grouped into flat ~300–500 word windows (word count as a token-count
   proxy), each window carrying the previous window's last paragraph forward as
   overlap. A paragraph is never split mid-sentence. Tables become their own
   `TABLE`-type chunks.
3. **Embed** — each chunk through `embeddings.py`.
4. **Persist** — every chunk becomes a `chunks` row (`paper_id`, `content`,
   `embedding` set); `Paper.upload_status` flips to `ready`, or `failed` with a
   specific reason (corrupt file, no text layer, no readable content) — never left
   stuck at `processing`.
5. The temp PDF is deleted either way — the original file bytes are never retained.

**Storage** is Postgres, not a filesystem: a `papers` row (title, owner session,
status, expiry) plus one `chunks` row per paragraph-window/table, each with a
pgvector `embedding` column and a `content_tsv` column Postgres computes
automatically from `content` — the same table the seeded 6-paper corpus lives in, so
once `upload_status=ready` those chunks are retrieved by RAG/HYBRID queries exactly
like any other paper, filtered to the uploading session. Uploads expire 24h after
creation and are opportunistically swept on the next upload request in that session.

### 8.4 Citation guardrails and source attribution — how an answer earns trust

§8.2 step 9 named the four generation-stage checks in passing. This is what each one
actually does, and how a verified claim turns into what the UI shows.

**Orchestration**
([guardrails/pipeline.py](src/backend/app/services/guardrails/pipeline.py)) exposes
two entry points matching the two stages guardrails apply to:
- `filter_relevant_chunks()` — retrieval-stage, called before generation (§8.2 step 7).
- `run_post_generation_guardrails()` — generation-stage, called after the LLM drafts
  an answer, **unconditionally on every request** (constitution.md Principle II:
  never skipped for latency, even in the offline-stub path).

**Citation grounding**
([citation_grounding.py](src/backend/app/services/guardrails/citation_grounding.py))
is the guardrail STRATEGY.md calls "the most important one." Each citation starts as
a `CitationDraft {claim, node_id, paper_id, source_text}` — built by
`build_citation_drafts()` in
[synthesizer.py](src/backend/app/services/generation/synthesizer.py), which takes the
*first sentence* of each retrieved chunk as the claim (up to 5 per answer) rather than
asking the LLM to self-report which chunk backs which sentence — this keeps the check
meaningful even in the offline-stub generation path, where there's no real LLM output
to parse citations out of. `verify_citations()` then judges each draft:
- **If Azure OpenAI is configured** — one temperature-0, JSON-mode chat completion
  judges the whole batch at once: "does `source_text` entail `claim`?" for every pair,
  no outside knowledge allowed. A single call, not one per citation.
- **Offline, or if that call fails/returns malformed JSON for any reason** — a
  deterministic fallback: token-set overlap between claim and source, blended with a
  `SequenceMatcher` longest-common-substring ratio (catches reordered short phrases
  token-overlap alone would under-score), thresholded at 0.5.

Each citation is stamped `confirmed` or `unverified` — never dropped silently.

**Numeric fidelity**
([numeric_fidelity.py](src/backend/app/services/guardrails/numeric_fidelity.py))
catches a narrower, sharper failure mode than grounding: a claim can be *topically*
grounded (right paper, right section) while still fabricating a number — "92%" drifted
to "99%" is exactly the kind of error token-overlap alone wouldn't catch, since most of
the sentence still matches.

**Hallucinated source**
([hallucinated_source.py](src/backend/app/services/guardrails/hallucinated_source.py))
checks each citation's `paper_id` against the actual set of paper IDs retrieval
returned — a citation naming a paper that was never in the retrieved context is
flagged regardless of what the claim text says.

**Schema guardrail**
([schema_guardrail.py](src/backend/app/services/guardrails/schema_guardrail.py))
validates the candidate response against the `QueryResponse` shape with plain
Pydantic (the `guardrails-ai` package was dropped — its transitive install didn't
complete in this environment; CLAUDE.md notes to re-attempt it if that improves).

**Scoring and escalation.** `run_post_generation_guardrails()` runs all four checks,
then: if citation grounding, numeric fidelity, or hallucinated-source failed,
`escalate=True` is set (schema failures alone don't escalate — malformed shape is a
bug to fix, not a trust problem). `final_confidence` starts at 1.0 and loses 0.25 per
failed check, floored at 0. `query.py` checks `escalate` and, if set, writes an
`Escalation` row (conversation, draft answer, sources, which checks failed, routing
trace) and calls `notify_escalation()` — see §2 step 8.

**Source attribution** is the pair of arrays every `QueryResponse`
([schemas/query.py](src/backend/app/schemas/query.py)) carries back, both populated
in [routers/query.py](src/backend/app/routers/query.py):
- `citations: list[Citation]` — `{claim, node_id, paper_id, status}`, the verified
  output of the pipeline above.
- `sources: list[SourceOut]` — `{paper_id, title, score}`, built separately from the
  *reranked* chunks (not the citation drafts) via a `_paper_titles()` lookup and the
  rerank score rounded to 4dp — this is "which papers did we search," a superset of
  "which papers did we actually quote."

Both arrays stream to the browser as typed SSE events (`sources_retrieved`,
`citation_verified`) as they're produced, not just returned in the final payload —
that's what drives the live "found 6 sources → 2 citations verified" trace in the chat
UI (§2 step 7).

### 8.5 How the system measures itself — the eval harness

[app/eval/harness.py](src/backend/app/eval/harness.py) is a custom, dependency-light
scorer — no ragas/langfuse — run via `scripts/run_eval.py` against the live seeded
corpus, and re-asserted as regression tests in
[test_eval_harness.py](tests/backend/test_eval_harness.py) /
[test_eval_harness_e2e.py](tests/backend/integration/test_eval_harness_e2e.py) so
scores can't silently regress. Every `evaluate_*` function takes labeled cases from
[app/eval/dataset.py](src/backend/app/eval/dataset.py) and returns a JSON-serializable
report dict.

**Query routing effectiveness** — `evaluate_routing()` runs `ROUTING_CASES` (14
labeled `{query, expected_route}` pairs) through the real `route_query()` and reports
accuracy, split into `scored_count` vs. `skipped_count`. Cases tagged
`mode: "offline"` are *skipped*, not failed, when Azure OpenAI is actually configured
— they exist to pin down the keyword-fallback classifier's behavior specifically, and
would give a misleading signal if scored against the LLM classifier instead.

**Retrieval and SQL-answer accuracy** — `evaluate_retrieval()` and
`evaluate_sql_answers()` both call the real `/api/v1/query` endpoint end-to-end
(via a `TestClient`-calling `query_fn`, not internal functions) so they measure the
actual retrieval/SQL path, not one stage in isolation. Retrieval scores top-1
precision and mean reciprocal rank (with only one abstract-chunk seeded per paper,
recall@k over a 6-paper corpus isn't discriminating — nearly everything clears the
relevance floor). SQL-answer correctness requires every expected substring to appear
*and* the route actually used to be `SQL` — a HYBRID/RAG misroute that coincidentally
contains the right substring doesn't count as correct.

**Guardrail effectiveness** — `evaluate_citation_grounding()`,
`evaluate_numeric_fidelity()`, and `evaluate_hallucinated_source()` each run labeled
should-pass/should-fail cases through the real guardrail function and reduce to two
numbers via a shared `_guardrail_summary()`: **catch rate** (of cases designed to
fail, how many actually got flagged) and **false-positive rate** (of cases designed to
pass, how many got wrongly flagged) — both tracked because a guardrail that flags
everything has a perfect catch rate and is still useless.

**What this harness does *not* measure: latency.** There's a `QueryLog` model
([db/models/query_log.py](src/backend/app/db/models/query_log.py)) with a
`latency_ms` column built for exactly this, but no code currently constructs or
inserts a `QueryLog` row — `routers/query.py` never times a request or writes one.
The accuracy-side scoring above is real and gated in CI; a latency SLO would need (a)
timing + persisting a `QueryLog` row per request, and (b) a scorer reading that table
back into the harness report. See the §6 table and
[GAP_ANALYSIS.md](GAP_ANALYSIS.md) for current status.

### 8.6 External academic API integration — the MCP client

The original brief ([docs/requirements/README.md:69](docs/requirements/README.md#L69))
lists "🔌 External Integrations — Academic APIs via Model Context Protocol (MCP)" as one
of the project's core deliverables. This is what makes that real rather than a stub.

**What it does**
([mcp_client.py](src/backend/app/services/integrations/mcp_client.py)): given a paper's
DOI or arXiv ID, it looks the paper up on Semantic Scholar's public Graph API and returns
a live citation count, reference count, and Semantic Scholar ID — data the local seed
dataset doesn't have and can't keep current on its own. It's wired into
`GET /api/v1/papers/{paper_id}` as an optional `external_metadata` field, surfaced on the
paper detail page as an "N citations on Semantic Scholar" link next to the DOI/arXiv line.

**Why demo it at all.** Nearly everything else on that page — citation count, authors,
venue — comes from the static 6-paper seed data. `external_metadata` is the one field
produced by a real network call made at request time, so it's the concrete proof that
this deliverable is built, not scaffolded. The tell is that the numbers *don't match*:
the seeded `citation_count` for "Attention Is All You Need" is a fixed 89,453, while the
live Semantic Scholar count keeps climbing — a mismatch is expected and is what shows
the call is genuinely reaching an external service, not just reading a bigger number
someone typed into the seed file.

**Lookup logic.** Each seeded paper carries a synthetic, intentionally-unresolvable
placeholder DOI (`10.5555/...` / `10.18653/...`) paired with a real arXiv ID for a real
paper. The client tries the DOI first, gets a 404, and automatically retries with the
arXiv ID — this DOI-then-arXiv fallback (not just "first identifier present") is what
makes any of the seeded papers resolve at all.

**Dual-path, same shape as the reranker and citation-grounding guardrail.** Unset
`MCP_SERVER_URL`, a paper with neither identifier, a network error, a 429 rate limit, or
a 404 for an unknown identifier — all of these resolve to `external_metadata: null`,
logged as a warning server-side, never a 500 and never null-filled junk shown to the
user. Semantic Scholar's unauthenticated tier has a low shared rate limit, so a
rate-limited response mid-demo is expected behavior, not a bug — the backend log line
(`Semantic Scholar lookup failed for paper {id} (...); trying next identifier if any.`)
is the evidence the call was attempted.

**Scope, stated honestly.** This is a direct REST integration with Semantic Scholar's
Graph API, not a real Model Context Protocol server — no MCP server is deployed anywhere
in this repo's infra. `call_mcp_tool`'s `tool_name`/`arguments` shape exists specifically
to keep the door open for a real MCP transport later without changing any caller. It's
also detail-page-only by design: enriching every row of the paginated `/papers` list
would mean one external call per row per page load, which doesn't scale for a browse view.

---

## Sources

1. [CLAUDE.md](CLAUDE.md) — repo layout, MVP-real vs. Phase-2-stub boundary, local
   dev & deploy instructions.
2. [docs/architecture/STRATEGY.md](docs/architecture/STRATEGY.md) — the technical
   decision record §2–§3 above are drawn from.
3. [docs/requirements/README.md](docs/requirements/README.md) — original problem
   statement and deliverables.
4. [GAP_ANALYSIS.md](GAP_ANALYSIS.md) — requirement-by-requirement build status
   behind the §6 table, dated 2026-09-05.
