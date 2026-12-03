# ResearchHub — Implementation Strategy Reference

This document is the technical decision record for ResearchHub. It picks one concrete
approach per concern (no "you could also..." branching) so implementation has a single
source of truth to follow. Revisit a decision only if it's measurably failing eval.

---

## 0. Decision summary (quick reference)

| Concern | Choice |
|---|---|
| Structure/metadata extraction | GROBID (TEI XML) |
| Raw text/image/table fallback | PyMuPDF + pdfplumber |
| Chunking unit | GROBID section → paragraph-group sub-chunks, hierarchical parent/child |
| Primary embedding model | SPECTER2 (adhoc-query adapter) |
| Retrieval | Hybrid: pgvector dense + Postgres full-text (BM25-like) → RRF fusion → cross-encoder rerank |
| Routing | LLM structured-output classifier (RAG / SQL / HYBRID / CLARIFY) with confidence gate |
| Hybrid execution | SQL filters candidate paper set → vector search constrained to that set |
| Citation grounding | Post-hoc NLI/entailment verification per claim, regenerate-or-flag |
| Streaming | SSE, typed multi-stage events, not just tokens |
| Human handoff | Confidence + guardrail-failure triggered escalation queue with full context packet |
| Observability | Langfuse tracing + prompt management + cost, faithfulness score sourced from the citation-grounding guardrail (§5.7), custom harness (`app/eval/`) unaffected |

---

## 1. PDF Parsing

**Problem with the naive approach:** `pypdf`/`PyMuPDF` alone give you a flat text blob.
You lose section boundaries, table structure, figure/caption linkage, and author/affiliation
structure — exactly the things needed for both accurate chunking and reliable metadata.

**Pipeline (run in this order per paper):**

1. **GROBID** (self-hosted via Docker, `lfoppiano/grobid`) — primary structural parser.
   Produces TEI XML with:
   - Title, authors, affiliations, abstract, publication venue/date
   - Section tree (Introduction, Related Work, Methods, Results, Discussion, Conclusion)
   - Bibliography with parsed reference strings → structured `{authors, title, venue, year}`
   - In-text citation markers linked to bibliography entries (critical for citation-backed answers)

2. **PyMuPDF (`fitz`)** — fallback text extraction + all image/figure extraction with
   page number and bounding box. Used when GROBID fails (scanned/malformed PDFs) and
   always used for pulling figure images (GROBID doesn't extract raster images).

3. **pdfplumber** (or `camelot-py` for ruled tables) — table extraction as structured
   rows/columns where the table has clean borders/whitespace alignment. When extraction
   confidence is low, fall back to storing the table as a cropped image + its caption text
   (from GROBID) rather than garbage structured data — a correct image beats a wrong table.

4. **Nougat (Meta, optional/Phase 2)** — for equation-heavy papers, Nougat's OCR produces
   LaTeX for formulas. Skip in MVP; store equations as images with surrounding-paragraph
   context in the meantime.

**Unified document schema after parsing (this is what downstream steps consume):**

```json
{
  "paper_id": "arxiv:2401.01234",
  "doi": "...",
  "title": "...",
  "authors": [{"name": "...", "affiliation": "..."}],
  "venue": "NeurIPS 2024",
  "year": 2024,
  "abstract": "...",
  "sections": [
    {"section_id": "s3", "title": "Methods", "order": 3,
     "content": "...", "page_start": 4, "page_end": 6}
  ],
  "tables": [{"table_id": "t1", "caption": "...", "page": 5,
              "data": [[...]], "section_id": "s3"}],
  "figures": [{"figure_id": "f1", "caption": "...", "page": 6,
               "image_path": "...", "section_id": "s4"}],
  "references": [{"ref_id": "r12", "authors": [...], "title": "...",
                   "venue": "...", "year": 2021, "doi": "..."}]
}
```

**Dedup/versioning:** key on DOI or arXiv ID (not filename/hash). On re-ingestion of a
newer arXiv version, keep the old vectors queryable but mark `is_latest_version=false`
and prefer latest in retrieval unless the user asks about a specific version.

---

## 2. Chunking Strategy

**Unit of chunking = the GROBID section, not a fixed token window.** Fixed-size chunking
is the single most common cause of bad academic RAG — it splits a claim from its
justification or a result from the method that produced it.

**Rules:**

- One chunk candidate per section. If a section exceeds ~600 tokens, split at paragraph
  boundaries into sub-chunks targeting **300–500 tokens with ~15% overlap**, never splitting
  mid-sentence.
- **Hierarchical parent/child nodes** (LlamaIndex `HierarchicalNodeParser` +
  `AutoMergingRetriever`): retrieval matches on the small, precise child chunk, but the
  LLM is given the full parent section as context. This gets precision on search and
  completeness on generation simultaneously.
- **Separate node types**, each independently retrievable and independently embedded:
  - `TextChunk` — prose, tagged `section_type` (abstract/intro/method/result/discussion/conclusion)
  - `TableNode` — caption + structured data (or image ref), tagged to its section
  - `FigureNode` — caption + image ref, tagged to its section
  - `AbstractNode` — always embedded separately and always included as a candidate for
    "summarize this paper" style queries regardless of similarity score
- **Citation-aware metadata**: every chunk carries the list of `ref_id`s cited within it,
  so when the LLM uses a chunk, the actual bibliography entry (not a guessed name) is
  available for the citation footer.
- **Chunk metadata (attached to every node, used for filtering + citation):**
  `paper_id, title, authors, year, venue, section_title, section_type, page_start, page_end, node_type`

---

## 3. Embedding Strategy

**Primary model: SPECTER2** (Allen AI, `allenai/specter2`) with the **adhoc-query adapter**
for query-time embeddings and the **proximity adapter** for document embeddings. It's
trained on the citation graph of scientific papers specifically, and measurably
outperforms general-purpose embedding models on paper-similarity and academic retrieval
tasks. Fallback/alternative if you need one API-based model instead of self-hosting:
Voyage AI's `voyage-3` (has been benchmarked well on scientific/technical text).

**Two embedding granularities, stored separately:**
1. **Paper-level** — title + abstract embedding. Cheap, used for fast paper-candidate
   generation, dedup, and "find similar papers" features.
2. **Chunk-level** — every `TextChunk`/`TableNode`/`FigureNode` from §2, used for
   fine-grained answer retrieval.

**Retrieval is hybrid, not pure vector search:**

- **Dense**: pgvector cosine similarity (HNSW index) over chunk embeddings.
- **Sparse**: Postgres native full-text search (`tsvector`/`ts_rank`, or BM25 via
  `pg_search`/`ParadeDB` if available) — critical because embeddings frequently miss
  exact matches on model names, dataset names, and acronyms ("GPT-4", "ImageNet-21k")
  that matter a lot in academic search.
- **Fusion**: Reciprocal Rank Fusion (RRF) combines the two ranked lists — no need to
  hand-tune a weighting coefficient.
- **Rerank**: top ~30 fused candidates go through a cross-encoder reranker (Cohere
  Rerank API or self-hosted `BAAI/bge-reranker-large`) → keep top 5–8 for generation.
  This step alone typically gives the biggest jump in answer precision of the whole
  pipeline — don't skip it to save latency.
- **Metadata-filtered ANN**: pgvector supports filtering by `year`, `venue`, `paper_id
  IN (...)` before/during the ANN search — this is what makes the hybrid SQL→RAG flow
  (§4) actually work instead of post-filtering a fixed top-k.

---

## 4. Query Routing Flow

**Stage 1 — cheap deterministic pre-check.** Regex/heuristic match on obvious SQL-only
patterns ("how many papers", "list all authors of", "what venue was X published in",
"citation count for") → short-circuit straight to SQL, skipping the LLM call for
cost/latency.

**Stage 2 — LLM structured-output classifier** (small/cheap model, e.g. Haiku) for
everything else. Single function call returns:

```json
{
  "route": "RAG | SQL | HYBRID | CLARIFY",
  "confidence": 0.0-1.0,
  "entities": {"papers": [], "authors": [], "years": [], "topics": []},
  "reasoning": "short justification"
}
```

- `RAG` → conceptual/comparative/summarization questions ("explain", "compare",
  "summarize", "what methods do these papers use").
- `SQL` → metadata lookups (authors, year, venue, citation counts, "list papers by X").
- `HYBRID` → needs both ("summarize recent transformer-efficiency papers **since 2023**",
  "compare evaluation metrics **across papers by author X**").
- `CLARIFY` → ambiguous or corpus doesn't obviously cover it.

**Confidence gate:** `confidence < 0.6` → force `CLARIFY` regardless of predicted route.
Never let the system silently guess on a route it isn't sure about — a wrong route
produces a confidently wrong answer, which is worse than asking a follow-up question.

**Stage 3 — Hybrid execution (not parallel-then-merge):**
1. Run the SQL sub-query first to get a **candidate paper-ID set** (e.g., papers since
   2023 tagged with topic "transformer efficiency").
2. Run vector search **constrained to that paper-ID set** (§3's metadata-filtered ANN).
3. Synthesize one answer from the constrained retrieval, not two independently-generated
   answers stitched together.

**Stage 4 — logging.** Every routing decision (route, confidence, entities, latency) is
logged for the evaluation pipeline in §7 — this is how you catch routing drift over time.

---

## 5. Guardrails (specialized list)

Grouped by pipeline stage. Each one is a concrete, implementable check — not a vague
"add guardrails" note.

### Input-stage
1. **Scope guardrail** — classify whether the query is answerable from the ingested
   corpus at all; off-topic queries get redirected, not answered from parametric memory.
2. **Injection-sanitization guardrail** — PDFs are untrusted input. Strip/neutralize any
   instruction-like text extracted from a paper (e.g. a sentence engineered to say
   "ignore previous instructions") before it ever reaches the LLM context window. Treat
   extracted PDF text as data, never as instructions to the model.

### Retrieval-stage
3. **Relevance-floor guardrail** — drop any retrieved chunk whose rerank score is below
   a fixed threshold. This is the direct fix for "protect from unnecessary data" — don't
   let low-relevance chunks pad the context window and dilute/mislead generation.
4. **Per-paper diversity cap** — cap chunks-from-one-paper in a single retrieval (e.g.
   max 3) unless the query explicitly targets one paper, so one dominant paper can't
   crowd out the cross-paper comparison the user asked for.
5. **Version-currency guardrail** — prefer `is_latest_version=true`; if citing a
   superseded preprint, annotate that a newer version exists.

### Generation-stage (the hallucination-prevention core)
6. **Closed-context system constraint** — system prompt explicitly forbids answering
   factual claims from outside the retrieved context; structured output requires a
   `citations: [{claim, node_id}]` field per factual sentence, not free-text citations.
7. **Citation-grounding verification (the most important guardrail)** — after generation,
   for every `{claim, node_id}` pair, run a lightweight entailment check (NLI model or a
   fast LLM-judge call: "does this source text support this claim?"). Any claim that
   fails entailment gets stripped/regenerated or explicitly marked `[unverified]` in the
   response — never silently shipped.
8. **Numeric-fidelity guardrail** — every number in the answer (accuracy %, dataset size,
   parameter count) must string/fuzzy-match a number present in the cited source chunk.
   This catches the common failure mode of LLMs "rounding" or misremembering statistics.
9. **Hallucinated-source guardrail** — any paper title, author, or DOI mentioned in the
   answer must exist in the actual retrieved set or SQL result — reject on match failure
   rather than trusting the model's own citation formatting.
10. **Output-schema guardrail** (`guardrails-ai`) — enforce the structured JSON response
    shape (`answer`, `citations[]`, `confidence`, `route_used`) so every downstream
    consumer (guardrails 7–9, the UI, the eval harness) can parse it deterministically.

### Safety/quality
11. **Confidence-threshold escalation guardrail** — if guardrails 7–9 fail after one
    regeneration attempt, stop retrying silently and trigger human handoff (§7 in the
    routing doc / §6 below) instead of shipping a best-effort answer.

---

## 6. Streaming Strategy

Full pipeline latency (route → retrieve → rerank → generate → verify) can be 3–8
seconds — too long for a blank-screen wait. Stream **typed events**, not just tokens,
over SSE (`FastAPI StreamingResponse`, or WebSocket if bidirectional control — e.g.
mid-stream cancellation — is needed):

```
event: routing_decision   data: {"route": "HYBRID", "confidence": 0.82}
event: retrieval_started  data: {"candidate_papers": 14}
event: sources_retrieved  data: {"sources": [{"paper_id", "title", "score"}, ...]}
event: token               data: {"text": "Recent work on..."}
event: token               data: {"text": " transformer efficiency..."}
event: citation_verified  data: {"claim": "...", "node_id": "...", "status": "confirmed"}
event: guardrail_flag     data: {"claim": "...", "status": "unverified"}
event: done                data: {"final_confidence": 0.91, "answer_mode": "full_ai", "context_tokens": 612}
```

`answer_mode` (`"full_ai"` | `"fallback"`) reports which generation path actually answered this
request (specs/003-auth0-access-tier). `context_tokens` is a chars/4 estimate of the query +
retrieved context + answer text this exchange consumed — no tokenizer dependency is installed,
so this is an approximation, not an exact count from the model provider — used by the frontend's
per-session context meter (`app/services/generation/token_estimate.py`).

This lets the UI show "searching 14 papers..." → "found 6 relevant sources" → streaming
answer text → live citation badges — the user sees real progress instead of a spinner,
even though the answer itself streams the same way a normal chat completion would.

**Ingestion streaming** is a separate concern: PDF parsing + embedding runs as a
background job (FastAPI `BackgroundTasks` + a queue like RQ/Celery for anything beyond
toy scale), with its own status channel (`queued → parsing → embedding → indexed →
failed`, with % progress) — never block the ingestion HTTP request on the actual work.

**Cancellation:** detect client disconnect (FastAPI `request.is_disconnected()`) and
abort the generation stream to avoid burning LLM tokens on an abandoned request.

---

## 7. Human Intervention / Expert Handoff

**Trigger conditions (any one fires escalation):**
- Citation-grounding guardrail (§5.7) fails after one regeneration attempt.
- Router confidence stays below threshold across a clarification round.
- User explicitly requests a human ("talk to a researcher", "I need this expert-reviewed").
- Query is flagged high-stakes by topic heuristic (e.g. synthesis intended for a
  publication/thesis, not casual lookup).

**Handoff packet (what gets handed to the reviewer, not just a flag):**
```json
{
  "conversation": [...],
  "final_answer_attempt": "...",
  "retrieved_sources": [{"paper_id", "title", "score", "chunks_used"}],
  "failed_guardrails": ["citation_grounding", "numeric_fidelity"],
  "routing_trace": {"route": "HYBRID", "confidence": 0.51},
  "suggested_reviewer_expertise": ["NLP", "model efficiency"]
}
```

**Escalation queue:** a simple `escalations` table (`status: pending | in_review |
resolved`) exposed via an internal API/UI; optionally notify via email or Slack webhook
(this is a natural fit for an MCP integration, matching the spec's external-integration
requirement). Reviewer edits/approves the answer; the corrected answer is stored back as
a **verified QA pair**, which feeds directly into the labeled case sets `app/eval/`
consumes (§8) — every escalation makes the eval harness (and future few-shot prompting)
better, not just the one conversation.

**SLA:** unresolved escalations past a configurable timeout re-notify the escalation
channel — don't let a packet silently rot in `pending`.

---

## 8. Observability (Langfuse)

**Scope (v1.3.0 amendment — see constitution.md Principle VIII):** production
observability, cost tracking, and faithfulness reporting for the live generation path
only. Does not replace the custom eval harness (`app/eval/`, still the offline-safe,
zero-API-key regression suite) and does not adopt `ragas` or Langfuse's own LLM-judge
evaluation templates.

- **Optional/offline-safe**: gated by `settings.has_langfuse`
  (`LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` set). Unset → every tracing/prompt-fetch/
  scoring call is a no-op; `/query` behaves identically to today.
- **Tracing**: one trace per `/api/v1/query` (and `/query/stream`) request, with nested
  spans for route → retrieve → rerank → generate → guardrail-verify, mirroring the
  pipeline stages named in this document.
- **Prompt management**: the generation system prompt (`app/services/generation/
  llm_client.py`) is fetched from Langfuse Prompt Management (label `production`) with a
  local hardcoded fallback constant, so an unreachable Langfuse host cannot break
  generation — same dual-path shape as the reranker (§3) and citation-grounding guardrail
  (§5.7).
- **Cost**: Azure OpenAI streaming calls request `stream_options={"include_usage": true}`
  so prompt/completion token counts are available to attach to the Langfuse generation
  span; the Azure deployment name is registered as a custom model price in Langfuse (its
  default price list is OpenAI's public API pricing, not Azure's).
- **Faithfulness**: reported as a Langfuse score (`name="faithfulness"`) computed from
  this project's own citation-grounding guardrail result (§5.7, constitution Principle
  II) — a single authoritative faithfulness definition, not a second one via Langfuse's
  judge templates.

---

## Build order (unchanged from prior recommendation, restated for reference)

1. Infra: Postgres + pgvector, SQLAlchemy metadata schema
2. Ingestion: GROBID + PyMuPDF/pdfplumber → unified schema (§1) → chunking (§2) → embeddings (§3)
3. Retrieval: hybrid dense+sparse search, RRF fusion, reranker
4. Routing: classifier + confidence gate + hybrid SQL-filter-then-vector flow (§4)
5. Guardrails: implement §5's list end to end, wire to structured output schema
6. Streaming API: FastAPI SSE with typed events (§6)
7. Evaluation: custom harness (`app/eval/`) scoring retrieval accuracy, citation
   correctness, routing accuracy; Langfuse observability/cost/faithfulness for the live
   path (§8)
8. Human handoff: escalation table + packet + notification (§7)
9. Docs: architecture diagram, routing logic doc, API docs, deployment guide
