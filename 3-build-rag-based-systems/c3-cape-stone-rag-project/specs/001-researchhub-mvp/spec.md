# Feature Specification: ResearchHub MVP

**Feature Branch**: `001-researchhub-mvp`

**Created**: 2026-08-28

**Status**: Draft

**Input**: User description: "Build a production-grade AI-powered academic paper
intelligence system (ResearchHub): ingest academic papers, answer natural-language
research queries via intelligently-routed RAG/SQL/hybrid retrieval, with
citation-grounding guardrails and human expert handoff. See
docs/architecture/STRATEGY.md and docs/requirements/README.md for the full decision
record and problem statement."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask a conceptual research question and get a cited answer (Priority: P1)

A researcher types a natural-language question about the ideas in the corpus ("Compare
attention-efficiency approaches across these papers since 2019") into the chat interface.
The system routes the query to RAG, retrieves relevant chunks via hybrid dense+sparse
search, streams a synthesized answer with inline per-claim citations, and shows a live
confidence/guardrail trail as it goes.

**Why this priority**: This is the core value proposition — the thing every other
requirement exists to support. Without it there is no product.

**Independent Test**: Start the backend against the seeded 6-paper corpus with zero API
keys configured, POST a conceptual query to `/api/v1/query/stream`, and confirm the full
typed SSE event sequence (`routing_decision` → `retrieval_started` →
`sources_retrieved` → `token`* → `citation_verified`* → `done`) is emitted in order, and
that the final answer's citations reference real seeded `paper_id`s.

**Acceptance Scenarios**:

1. **Given** the seeded corpus is loaded, **When** a user asks "Compare attention
   efficiency approaches across these papers", **Then** the response routes to `RAG` or
   `HYBRID`, cites at least one of the six seeded papers, and every citation has a
   `status` of `confirmed` or `unverified` (never omitted).
2. **Given** no `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` is configured, **When** the
   same query is submitted, **Then** the system still returns a well-formed response using
   the documented offline fallback (keyword-routing, stub token stream) instead of
   crashing.

---

### User Story 2 - Ask a metadata question and get an exact structured answer (Priority: P1)

A researcher asks a factual metadata question ("How many papers cite 'Attention Is All
You Need'?", "List all authors of the FlashAttention paper"). The system short-circuits
to the SQL route (Stage 1 heuristic, no LLM call needed) or the Stage 2 classifier, runs
the query against the metadata schema, and returns an exact, non-hallucinated answer.

**Why this priority**: Metadata lookups are the cheapest, most reliable query type and
validate the routing/guardrail machinery end-to-end without depending on generation
quality — a strong foundation for the harder RAG path.

**Independent Test**: POST "How many papers were published in 2019?" to
`/api/v1/query`; confirm `route_used: "SQL"` and the count matches the seeded data
(2 papers: Sparse Transformers, BERT).

**Acceptance Scenarios**:

1. **Given** the seeded corpus, **When** a user asks "List all authors of the
   FlashAttention paper", **Then** `route_used` is `SQL` and the answer names exactly Tri
   Dao and Daniel Y. Fu.
2. **Given** a question mixing metadata and concept ("summarize papers by Tri Dao since
   2020"), **When** submitted, **Then** `route_used` is `HYBRID` and the SQL sub-query
   constrains the candidate paper set before vector search runs (STRATEGY §4 Stage 3).

---

### User Story 3 - Browse papers and see full metadata (Priority: P2)

A researcher browses the paper catalog, filters by year/venue/author/keyword, and opens
a single paper to see its full metadata plus citing/cited paper titles.

**Why this priority**: Supports discovery and trust-building (verifying the corpus
before trusting synthesized answers) but the system delivers value even if a user only
ever uses the chat interface.

**Independent Test**: `GET /api/v1/papers?year=2022` returns only FlashAttention (the
one seeded 2022 paper); `GET /api/v1/papers/{paper_id}` for "Attention Is All You Need"
returns its 2 authors, 6 keywords, and the 4 papers that cite it.

**Acceptance Scenarios**:

1. **Given** the seeded corpus, **When** `GET /api/v1/papers?keyword=flash+attention` is
   called, **Then** exactly the papers tagged with that keyword are returned.
2. **Given** a `paper_id` that doesn't exist, **When** `GET /api/v1/papers/{paper_id}` is
   called, **Then** the API returns 404, not a silently empty 200.

---

### User Story 4 - Escalate to a human when the system isn't confident (Priority: P2)

When citation-grounding fails after one regeneration attempt, or routing confidence
stays below the gate threshold, the system creates an escalation record with a full
handoff packet instead of shipping a best-effort answer. A reviewer can list pending
escalations and mark one resolved.

**Why this priority**: Directly implements the "human expert handoff" deliverable and is
what keeps the system honest about its own limits — without it, guardrail failures have
no defined downstream behavior.

**Independent Test**: Force a guardrail failure (e.g. a claim citing a `node_id` that
doesn't exist in the retrieved set), confirm an `Escalation` row is created with
`status=pending` and a non-empty `failed_guardrails` list, then `POST
/api/v1/escalations/{id}/resolve` and confirm its status flips to `resolved`.

**Acceptance Scenarios**:

1. **Given** a guardrail failure occurs, **When** the pipeline finishes, **Then**
   `GET /api/v1/escalations` includes the new record with `status: pending`.
2. **Given** a pending escalation, **When** `POST
   /api/v1/escalations/{id}/resolve` is called, **Then** its status becomes `resolved`
   and it no longer appears in the default (pending-only) listing.

### Edge Cases

- What happens when a query's routing confidence is below 0.6? → System forces
  `route_used: "CLARIFY"` and returns a clarifying question instead of guessing
  (STRATEGY §4).
- How does the system handle a query about a paper not in the seeded corpus? → Scope
  guardrail should keep the answer from being generated from parametric memory; ideally
  routes to `CLARIFY` or returns zero sources with an honest "not in corpus" answer.
- What happens when the LLM API keys are absent? → Documented offline fallback: keyword
  heuristic routing, stub token stream clearly labeled as such — never a crash, never a
  silently fabricated answer presented as real.
- What happens when a citation's claim doesn't match any retrieved chunk's text (fuzzy
  overlap check fails)? → Guardrail marks that citation `unverified`; escalation is
  triggered if this happens for the primary claim of the answer.
- What happens when a client disconnects mid-stream? → Server detects disconnect and
  stops generating rather than burning further tokens (STRATEGY §6).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST expose `GET /health` returning `{"status": "ok", "db": "ok"}`
  when the database is reachable (and a degraded-but-non-crashing response when it is
  not).
- **FR-002**: System MUST expose `GET /api/v1/papers` returning a paginated
  `{items[], total, page, page_size}` list filterable by `year`, `venue`, `author`,
  `keyword` query params, and `GET /api/v1/papers/{paper_id}` returning full paper detail
  including authors, keywords, and citing/cited paper titles.
- **FR-003**: System MUST expose `POST /api/v1/query` returning
  `{answer, citations[], confidence, route_used, sources[]}` and `POST
  /api/v1/query/stream` emitting the typed SSE event sequence defined in
  `app/services/streaming/events.py` (`routing_decision`, `retrieval_started`,
  `sources_retrieved`, `token`, `citation_verified`, `guardrail_flag`, `done`).
- **FR-004**: System MUST classify every query into `RAG | SQL | HYBRID | CLARIFY` via a
  two-stage router (regex pre-check, then LLM/offline-keyword classifier) and force
  `CLARIFY` whenever confidence is below 0.6.
- **FR-005**: System MUST run hybrid retrieval (dense pgvector + sparse full-text, fused
  via RRF) for any query touching the vector store — never a single-mode search.
- **FR-006**: System MUST run every generated answer's citations through the
  citation-grounding, relevance-floor, hallucinated-source, and numeric-fidelity
  guardrails before marking the response final, and mark unverifiable claims
  `unverified` rather than dropping or silently shipping them as confirmed.
- **FR-007**: System MUST create an `Escalation` record with a full handoff packet
  (conversation, final answer attempt, retrieved sources, failed guardrails, routing
  trace) when a guardrail fails after one regeneration attempt or routing confidence
  stays low, and expose `GET /api/v1/escalations` and `POST
  /api/v1/escalations/{id}/resolve` to manage the queue.
- **FR-008**: System MUST run correctly with zero `AZURE_OPENAI_API_KEY`/
  `AZURE_OPENAI_ENDPOINT` configured, using documented offline fallbacks for routing
  classification and generation, never crashing or hanging.
- **FR-009**: System MUST persist the seeded 6-paper sample corpus (papers, authors,
  paper_authors, keywords, paper_keywords, citations) exactly as defined in
  `docs/requirements/sample_database_schema.sql`, plus one `Chunk` row per paper
  embedding its abstract.
- **FR-010**: Phase-2 capabilities (GROBID/PyMuPDF ingestion, SPECTER2 embeddings,
  cross-encoder rerank, real NLI citation-grounding, MCP client, ragas/langfuse eval)
  MUST exist as real Python modules whose functions raise `NotImplementedError` with a
  docstring pointing at the relevant STRATEGY.md section, and MUST NOT be wired into any
  live route.

### Key Entities *(include if feature involves data)*

- **Paper**: core bibliographic record — title, abstract, publication year/venue, DOI,
  arXiv ID, citation count, `is_latest_version`. Mirrors `sample_database_schema.sql`.
- **Author**: name, affiliation, email, ORCID, h-index; linked to papers via
  **PaperAuthor** (author position, is_corresponding).
- **Keyword**: controlled vocabulary term + category; linked to papers via
  **PaperKeyword**.
- **Citation**: directed edge between a citing paper and a cited paper, with optional
  citation-context text.
- **Chunk**: a retrievable unit of paper content (abstract for MVP; section/table/figure
  chunks are the Phase-2 ingestion path) — node type, parent chunk, section metadata,
  cited ref IDs, embedding vector, full-text search vector.
- **QueryLog**: one row per routing decision — route, confidence, entities, latency —
  for future eval/drift analysis.
- **Escalation**: a human-handoff record — status (`pending|in_review|resolved`), the
  full handoff packet, failed guardrails, suggested reviewer expertise.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A conceptual query over the seeded corpus returns a first SSE event
  (`routing_decision`) within 500ms and completes the full typed event sequence with no
  missing/malformed events, verified by `tests/backend/test_sse_events_contract.py`.
- **SC-002**: 100% of `POST /api/v1/query` responses conform to the
  `{answer, citations[], confidence, route_used, sources[]}` schema — enforced by the
  output-schema guardrail, not just by convention.
- **SC-003**: All 6 seeded papers are independently retrievable and correctly filterable
  by year, venue, author, and keyword via `GET /api/v1/papers`.
- **SC-004**: The system runs `uv run pytest` green (DB-free tests always; `@pytest.mark.db`
  tests too once Postgres is up) with zero API keys configured in the environment.
- **SC-005**: `docker build -f src/backend/Dockerfile src/backend` succeeds, proving
  Render deploy parity without requiring an actual Render deployment.

## Assumptions

- The seeded 6-paper corpus (`docs/requirements/sample_database_schema.sql`) is
  sufficient for MVP acceptance testing; full-scale ingestion of arbitrary PDFs is
  Phase-2 (GROBID pipeline documented but not wired in).
- `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` are very likely absent in the development
  and grading environment; every "real" MVP feature must degrade gracefully rather than
  depend on them being present.
- SPECTER2 embeddings, cross-encoder reranking, and true NLI-based citation grounding are
  measurably better than their MVP substitutes (`text-embedding-3-small`, RRF-only
  fusion, fuzzy/substring overlap) but are out of scope for this pass; the substitutes
  are good enough to demonstrate the full pipeline shape end-to-end.
- The frontend (`src/frontend/`, Next.js) is implemented by a parallel workstream against
  the same API/SSE contracts defined here; this spec does not restate frontend UI
  requirements beyond the contract shapes those routes must honor.
