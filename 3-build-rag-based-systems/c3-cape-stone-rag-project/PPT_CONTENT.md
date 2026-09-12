# ResearchHub — Presentation Content (PPT Source)

> **Purpose of this file:** slide-by-slide content, ready to paste into PowerPoint /
> Google Slides / Beautiful.ai / Marp. Each `##` is one slide: a title, bullet
> content for the slide body, and a "Speaker notes" line for what to say out loud.
> Sourced from `TECHNICAL_OVERVIEW.md`, `HANDOVER.md`, `PROJECT_FLOW.md`,
> `DEMO_SCRIPT.md`, `GAP_ANALYSIS.md`, and `docs/architecture/STRATEGY.md` — read
> those for full depth; this file is the distilled, presentable version.
>
> Suggested deck length: **20 slides**, ~15–18 min talk + demo.

---

## 1. Title

**ResearchHub — AI-Powered Academic Paper Intelligence System**

- Ask natural-language questions across a corpus of academic PDFs
- Every answer is citation-grounded, traced back to the exact passage it came from
- Capstone Project · [Your Name] · [Date]

Speaker notes: One-line hook — "This system reads a stack of research papers and lets you interrogate them like a colleague who's actually read every word, and who never bluffs."

---

## 2. Agenda

1. The problem
2. What ResearchHub does (demo preview)
3. System architecture
4. How a question flows end-to-end
5. Guardrails — why answers can be trusted
6. Evaluation — proving it works, not just claiming it
7. What's real vs. what's Phase 2
8. Challenges & real bugs found along the way
9. Roadmap
10. Live demo + Q&A

Speaker notes: Set expectations — this is a working system, not a mockup; there's a live demo at the end.

---

## 3. The Problem

- A literature review means reading dozens of dense, jargon-heavy PDFs just to answer
  one cross-paper question — *"What evaluation metrics do these five papers use, and where do they disagree?"*
- **Keyword search** finds pages that mention the right words — it doesn't compare
  methods across papers or verify a claim against the source.
- **Plain LLM chat** answers fluently but confidently — and can hallucinate facts,
  numbers, and citations that were never in the paper.
- **The gap:** an assistant that's both conversational *and* honest about what it
  actually knows.

Speaker notes: This motivates every design decision that follows — especially guardrails.

---

## 4. What ResearchHub Does

- **Ingests** academic PDFs — parses, chunks, embeds, stores them
- **Answers** natural-language questions via intelligently-routed retrieval:
  SQL (facts) / RAG (concepts) / Hybrid (both) / Clarify (when unsure)
- **Grounds** every claim in a citation the user can verify against the source
- **Hands off** to a human expert when it isn't confident enough to answer
- Runs **fully offline with zero API keys** — every AI-dependent stage has a
  documented, deterministic fallback (Azure OpenAI is an optional upgrade, not a
  hard dependency)

Speaker notes: The "zero API keys" point is a genuine engineering flex — worth pausing on. It means the whole pipeline is demonstrably real, not "would work if we had a key."

---

## 5. System Architecture

```mermaid
flowchart TB
    U["Researcher (browser)"] -->|"ask / upload"| FE["Next.js frontend\nchat UI · papers browser"]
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

- Two apps, one documented HTTP/SSE contract
- Postgres is the single source of truth — paper text (as vectors) *and* metadata (as rows)

Speaker notes: Walk left to right — browser asks a question, it streams through five pipeline stages, database backs all of it, Azure OpenAI is optional and bolted on, not load-bearing.

---

## 6. Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router) · TypeScript · Tailwind CSS · SSE via `fetch`+`ReadableStream` |
| Backend | Python 3.12 · FastAPI · SQLAlchemy + Alembic · uv · Pydantic |
| Data | PostgreSQL · pgvector (dense embeddings) · Postgres full-text search (sparse) |
| AI / Ingestion | Azure OpenAI (chat + embeddings, optional) · PyMuPDF + pdfplumber · GROBID · Cohere rerank (optional) |
| Auth | Auth0 (RS256 JWT, cost-control access gate) |
| Integrations | Semantic Scholar Graph API (MCP-style client) |
| Deployment | Render (backend + managed Postgres) · Vercel (frontend) · Docker Compose (local) |
| Process | GitHub spec-kit (spec → plan → tasks workflow) |

Speaker notes: Each piece is picked per concern and swappable — not one monolithic "AI framework."

---

## 7. End-to-End Flow: Upload a Paper

```
Browser → POST /api/v1/uploads (X-Session-Id header)
        → 202 Accepted, Paper.upload_status = "processing"
        → background task:
            1. Parse   — GROBID (if configured) → PyMuPDF/pdfplumber fallback
            2. Chunk   — ~300–500 word windows, paragraph-safe, tables as own chunks
            3. Embed   — Azure OpenAI or deterministic offline embedding
            4. Persist — one `chunks` row per window/table, pgvector embedding set
        → Paper.upload_status = "ready" (or "failed" with a specific reason)
```

- Session-scoped: uploads are isolated per browser session, expire after 24h
- The temp PDF file is deleted either way — original bytes are never retained
- Table extraction (pdfplumber) always runs independently of the text path used

Speaker notes: Mention the real bug caught here — session isolation (session A's uploads leaking into session B's corpus listing) was found and fixed, not theoretical.

---

## 8. End-to-End Flow: Ask a Question

```
Question (SSE) → Routing → Retrieval → Reranking → Generation → Guardrails → Stream to UI
```

1. **Routing** — regex short-circuit for obvious metadata questions, else an LLM
   classifier (with an offline keyword fallback) labels `SQL` / `RAG` / `HYBRID` /
   `CLARIFY`; low confidence is force-routed to `CLARIFY` rather than guessing.
2. **Retrieval** — dense vector search (pgvector) + sparse full-text search, merged
   with **Reciprocal Rank Fusion** (no hand-tuned weights).
3. **Reranking** — Cohere rerank API (if configured) or a deterministic scorer
   (token/number/table overlap), cut to top 8.
4. **Relevance floor** — drops chunks with near-zero absolute overlap with the
   query, so a totally off-topic question can't get a confidently wrong answer.
5. **Generation** — LLM answers *only* from retrieved passages, with a
   `{claim, source}` citation on every factual sentence.
6. **Guardrails** — entailment, numeric-fidelity, hallucinated-source, and schema
   checks run on every answer, unconditionally.
7. **Stream** — typed SSE events (`retrieval_started`, `sources_retrieved`, `token`,
   `citation_verified`, `done`) drive a live pipeline trace in the UI.

Speaker notes: This is the core of the system — worth the most air time. Tie each stage back to a UI element the audience will see in the demo (dev-tools dock: Sources/Retrieval/Context/Guards).

---

## 9. Query Routing in Detail

- **Stage 1 — regex short-circuit** (`heuristics.py`): catches obvious patterns —
  *"how many papers…"*, *"who wrote…"*, *"citation count for…"* — routes straight to
  `SQL`, confidence 0.95, **no LLM call at all**.
- **Stage 2 — LLM classifier with offline fallback** (`classifier.py`): Azure OpenAI
  returns `{route, confidence, entities, reasoning}` as JSON when configured;
  otherwise a two-word-list keyword heuristic decides, deliberately capped at
  confidence 0.4–0.7 so it never looks as trustworthy as a real model decision.
- **Confidence gate** (`router.py`): anything under 0.6 is force-overridden to
  `CLARIFY` — a wrong route is treated as worse than asking a follow-up question.

Speaker notes: The "confidence gate forces CLARIFY" design is a good example of choosing honesty over answering at all costs.

---

## 10. Hybrid Retrieval — Why Two Search Methods

| Search type | Finds | Misses |
|---|---|---|
| Dense (vector / pgvector) | Meaning, paraphrases | Exact model/dataset names, acronyms |
| Sparse (Postgres full-text) | Exact terms | Paraphrased concepts |

- Both run in parallel; ranked lists merged via **Reciprocal Rank Fusion**:
  `score = Σ 1/(60 + rank)` per list — a passage ranked highly by *either* method
  rises to the top, no hand-tuned blending weight needed.
- For `HYBRID` routes, a SQL pre-filter narrows the candidate paper set first
  (e.g. "papers since 2023") before either search runs.
- Second-stage reranker sharpens the top-30 fused candidates down to the 8 actually
  shown to the LLM.

Speaker notes: This slide answers "why not just use embeddings?" — a question technical reviewers will likely ask.

---

## 11. Guardrails — How an Answer Earns Trust

Four checks run on **every** generated answer, unconditionally, never skipped for latency:

| Guardrail | Checks | Fallback when no LLM key |
|---|---|---|
| **Citation grounding** | Does the cited source text actually entail the claim? | Token-overlap check |
| **Numeric fidelity** | Does every number in the answer appear in its cited source? | Same, deterministic |
| **Hallucinated source** | Does every cited paper/chunk actually exist in the retrieved set? | Always deterministic |
| **Schema** | Does the response match the required output shape? | Plain Pydantic validation |

- A failed check costs `0.25` off `final_confidence`; repeated failure triggers
  **escalation to a human reviewer** instead of shipping a best-effort guess.
- Model-backed (LLM-judge / Cohere) when API keys are configured, deterministic
  offline scorer otherwise — **dual-path everywhere, never a hard dependency**.

Speaker notes: This is the safety story — the thing that separates this from "just call GPT and hope."

---

## 12. Human Escalation

- Triggered automatically when: guardrails keep failing, confidence stays low, or
  the user explicitly asks for a human.
- Packages the **full context** into an `Escalation` record: conversation history,
  draft answer, retrieved sources, which specific guardrail checks failed.
- Visible in the app under `/escalations` — a real data model and API, populated
  automatically by the pipeline (rich reviewer-facing UI remains a Phase-2 item).

Speaker notes: Emphasize this is the opposite of silent failure — the system explains *why* it's asking for help.

---

## 13. Authentication & Cost-Control Gate (Auth0)

- Cinematic login page → Auth0 login → redirected to `/ask`; `/ask`, `/papers`,
  `/papers/[id]` are protected routes.
- Backend verifies Auth0 JWTs (RS256/JWKS) — **fails open** for AI cost gating: an
  unpermitted user degrades to the offline fallback answer, never an error or a
  broken request.
- Deliberately the inverse of Skills/Guards' auth dependency, which **fails
  closed** (401 on any unverifiable token) — two different gates for two different
  risk profiles (cost control vs. data ownership), documented in the project
  constitution.

Speaker notes: Good technical-depth talking point if asked about security design — "fail open vs fail closed" was a deliberate, documented choice, not an inconsistency.

---

## 14. External Integrations

- **Semantic Scholar Graph API** (`mcp_client.py`) — live citation-graph lookups
  (citation count, reference count, external URL) surfaced on the paper detail
  page; tries DOI then arXiv ID; returns `None` (never raises) when unconfigured,
  unmatched, or rate-limited.
- **GROBID** — structural PDF parsing (title/authors/venue/year/section-tree)
  as the primary parser when configured, with automatic fallback to
  PyMuPDF/pdfplumber on any failure — same dual-path shape as every other
  integration in the system.
- **Skills / Guards / Usage** (spec 004) — user-authored generation instructions
  and content rules, backed by real Postgres tables and CRUD endpoints, plus a
  real usage-analytics dashboard aggregating `papers`/`query_logs`/`escalations`.

Speaker notes: These are the "beyond MVP" integrations — good evidence of depth if the audience is technical.

---

## 15. Evaluation — Proving It Works

- Custom, dependency-light evaluation harness (`app/eval/`) — deliberately chosen
  over ragas/langfuse for this project's dependency-weight tradeoff (documented
  rationale in `app/eval/__init__.py`).
- Scores against the real seeded corpus, via the real `/api/v1/query` endpoint —
  not mocked:
  - **Routing accuracy** (14 labeled cases)
  - **SQL-answer correctness** (8 cases)
  - **Retrieval accuracy** — top-1 + mean reciprocal rank (6 cases)
  - **Guardrail catch-rate / false-positive-rate** (all 3 claim-level guardrails)
  - **Latency** per route family against a 3–8s SLO
  - **Cross-paper reasoning quality** — real LLM-judge call, skipped (not failed)
    when the environment can't produce a genuine `full_ai` answer
- Wired into the automated test suite (`uv run pytest`) as a genuine **regression
  gate** — run standalone via `uv run python scripts/run_eval.py`.
- Currently scores **100%** on deterministic metrics against the seeded corpus;
  latency and cross-paper reasoning are measured against the real pipeline, so an
  occasional real breach is expected and is the point of measuring it.

Speaker notes: Strong closing technical point — "has this harness ever caught a real bug?" Yes — see next slide.

---

## 16. What's Real vs. What's Phase 2

| Capability | Status |
|---|---|
| Query routing (RAG/SQL/Hybrid/Clarify) | ✅ Working |
| Hybrid retrieval + reranking | ✅ Working |
| Guardrails (citation, numeric, schema, relevance) | ✅ Working |
| Streaming chat UI with live pipeline trace | ✅ Working |
| PDF upload → chunk → embed | ✅ Working |
| Structured metadata (authors, venues, citations) | ✅ Working |
| GROBID structural parsing | ✅ Working (dual-path, wired into uploads) |
| External academic API (Semantic Scholar) | ✅ Working |
| Accuracy eval harness | ✅ Working |
| Escalation to a human reviewer | ⚠️ Partial — data model + API done, no reviewer UI yet |
| Equation/figure extraction (Nougat) | ❌ Phase 2 — documented stub, raises `NotImplementedError` |
| SPECTER2 academic embeddings | ❌ Phase 2 |
| Celery/RQ background workers | ❌ Phase 2 (not needed at MVP scale) |

- Project constitution principle: Phase-2 gaps **raise `NotImplementedError`
  pointing at the relevant design doc** — never a silent no-op that looks finished
  but isn't.

Speaker notes: Slide for credibility — shows the team can draw an honest, principled line between "done" and "not yet," which is rarer than it sounds in capstone projects.

---

## 17. Challenges & Real Bugs Found

Concrete engineering stories — each found via live testing, not code review:

1. **Off-topic questions got confidently wrong answers.** RRF/rerank scores are
   relative (best-of-set always ≈1.0), so with only one uploaded paper, an
   unrelated question ("what's the weather today?") scored a perfect match. Fixed
   by adding an **absolute** token-overlap floor, independent of relative rank.
2. **...and the first fix had its own bug** — the overlap check didn't exclude
   stopwords, so "is/a/the" alone let off-topic questions slip through anyway.
   Fixed with a stopword list + minimum token length.
3. **Every RAG/HYBRID answer was silently capped at 75% confidence** — a schema
   guardrail check was validating against a dict missing a required field, so it
   failed on *every* call, applying an invisible constant penalty. No test caught
   it because nothing asserted a real `final_confidence` value end-to-end.
4. **The most important guardrail (citation-grounding LLM-judge) was silently
   never running** — the deployment's reasoning-style chat model rejected
   `temperature=0` with an HTTP 400, so every real call silently fell back to the
   offline overlap check. Found while building the eval harness, not by manual QA.
5. **Session isolation bug** — one user's uploaded papers were leaking into another
   session's corpus listing and SQL counts.

Speaker notes: This is the most "senior engineer" slide in the deck — it shows debugging discipline and that testing/eval actually caught real production-shaped bugs, not just style nits.

---

## 18. Roadmap / Future Work

- Rich reviewer-facing UI for human escalation handoff
- Equation & figure extraction (Nougat) on top of GROBID's structural parsing
- SPECTER2 domain-specific academic embeddings
- Larger benchmark/eval datasets beyond the 6-paper seed corpus
- Cloud paper storage, deployment observability, background job queue at scale
- Formal ragas/langfuse dashboards if/when the dependency tradeoff changes

Speaker notes: Frame as "deliberately deferred," not "ran out of time" — ties back to slide 16's Phase-2 principle.

---

## 19. Live Demo

Suggested flow (see `DEMO_SCRIPT.md` for full script):

1. Log in via Auth0 → land on `/ask`
2. Browse the seeded corpus (`/papers`)
3. Ask a **factual** question → SQL route (e.g. "Who wrote Attention Is All You Need?")
4. Ask a **conceptual** question → RAG route (e.g. "Explain the FlashAttention memory technique")
5. Ask a question needing both → HYBRID route
6. Ask an **out-of-scope** question → show the relevance-floor safety net in action
7. Upload a new PDF → watch it parse, chunk, and become queryable
8. Ask about the uploaded paper → cite a specific table value
9. Show the live pipeline trace dev-tools dock (Sources / Retrieval / Context / Guards)
10. Run `uv run python scripts/run_eval.py` → show the scorecard live

Speaker notes: Keep each step under 60 seconds; the trace dock doing its job live is more persuasive than any slide.

---

## 20. Summary / Q&A

- ResearchHub: a **real, working** RAG system — routing, hybrid retrieval,
  guardrails, streaming, human handoff, all genuinely implemented and tested.
- Runs with **zero API keys**; Azure OpenAI, Auth0, GROBID, Cohere, and Semantic
  Scholar are all optional upgrades layered on top of a fully functional offline core.
- Honest about scope: Phase-2 gaps are documented and loud, never silently faked.
- Proven, not just claimed: a custom eval harness regression-gates routing,
  retrieval, guardrail, latency, and reasoning quality — and has already caught
  real bugs.

**Questions?**

Speaker notes: Close by inviting the toughest question first ("what would break this in production?") rather than waiting for it — shows confidence in the honest-scope framing.

---

## Appendix: Anticipated Q&A (from DEMO_SCRIPT.md §"Anticipated questions")

Keep this out of the slide deck itself; use as prep notes before Q&A. See
`DEMO_SCRIPT.md` lines 428+ for the full list of anticipated questions and answers
if you want to rehearse further.
