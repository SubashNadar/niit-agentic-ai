# ResearchHub Constitution

## Core Principles

### I. Hybrid Retrieval Is Never Single-Mode
Every retrieval path that touches the vector store MUST combine dense (pgvector cosine)
and sparse (Postgres full-text `tsvector`/`ts_rank`) signals fused via Reciprocal Rank
Fusion (RRF), per `docs/architecture/STRATEGY.md` §3. A retrieval code path that queries
only the embedding column or only full-text search is a constitution violation, not a
performance shortcut — academic search relies on exact matches (model names, dataset
names, acronyms like "GPT-4") that pure dense retrieval measurably misses. The Phase-2
cross-encoder rerank stage may be absent (documented stub), but the dense+sparse+RRF
fusion itself is MVP-mandatory, not optional.

### II. Citation-Grounding Guardrail Is Never Bypassed For Latency
Every generated answer's `citations: [{claim, node_id}]` entries MUST pass through the
citation-grounding check (STRATEGY §5.7) before being marked `confirmed`. This guardrail
may be implemented at reduced fidelity in the MVP (fuzzy/substring overlap instead of a
full NLI entailment model — see the MVP-real vs Phase-2-stub table in the implementation
plan), but it MUST run on every request, unconditionally. Skipping it "just this once" to
save a few hundred milliseconds is explicitly forbidden — a fast wrong answer is worse
than a slightly slower honest one. Failed claims are marked `unverified` in the response,
never silently dropped or silently shipped as `confirmed`.

### III. Every Generation Response Conforms To The Structured Contract
Every response from `POST /api/v1/query` and every terminal state of
`POST /api/v1/query/stream` MUST conform to the shape
`{answer, citations[], confidence, route_used, sources[]}` exactly as defined in
`app/schemas/query.py` and mirrored in `app/services/streaming/events.py`. No endpoint
may return free-text citations, an untyped confidence value, or an undocumented route
label. This is the contract a parallel frontend implementation is coded against — any
change to field names or event names is a breaking change requiring a version bump and
coordinated update, never a silent drift.

### IV. Phase-2 Stubs Are Loud, Never Silent No-Ops
Any capability explicitly deferred to Phase 2 (GROBID ingestion, PyMuPDF/pdfplumber
fallback, SPECTER2 embeddings, cross-encoder rerank, MCP client, ragas/langfuse eval,
Celery/RQ workers — see the MVP-real vs Phase-2-stub table) MUST exist as a real Python
module with a real function signature that raises `NotImplementedError` with a docstring
pointing at the relevant `docs/architecture/STRATEGY.md` section. It MUST NOT be wired
into any live route, and it MUST NOT silently return an empty/default result that could
be mistaken for a working feature. A reviewer reading the stub alone must understand
exactly what is missing and where the design decision for the real version lives.

### V. Confidence Gates Prevent Confidently Wrong Answers
The routing classifier's confidence gate (`confidence < 0.6` → force `CLARIFY`, STRATEGY
§4) and the guardrail pipeline's escalation trigger (STRATEGY §7) are safety mechanisms,
not tunable knobs to raise "success rate." The system MUST ask a clarifying question or
escalate to a human rather than silently guess on low-confidence routing or unverified
citations. Any change to these thresholds requires a documented rationale tied to
measured eval results, never a blanket relaxation to make more queries "succeed."

## Technology & Scope Constraints

- **Stack is locked**: FastAPI + SQLAlchemy 2.0 + Alembic + Postgres/pgvector on the
  backend (Python 3.12 via `uv`), Next.js 15 App Router + TypeScript + Tailwind on the
  frontend. Do not introduce a second ORM, a second migration tool, or a second frontend
  framework without a constitution amendment.
- **MVP dependency boundary is explicit**: `pymupdf`, `pdfplumber`,
  `sentence-transformers`/SPECTER2 adapters, `cohere`/`FlagEmbedding`, `ragas`,
  `langfuse`, `celery`/`rq`+`redis`, `grobid-client-python` are Phase-2 dependencies and
  MUST NOT be added to `src/backend/pyproject.toml` in this pass, even transitively via a
  convenience package — they exist only as documented Phase-2 stub signatures per
  Principle IV.
- **Offline-safe by default**: every code path MUST detect a missing
  `ANTHROPIC_API_KEY`/`OPENAI_API_KEY` and fall back to a documented, clearly-labeled
  offline behavior (keyword-based routing classification, a stub token stream, a
  deterministic fallback embedding) rather than crashing. The system must be runnable and
  testable end-to-end with zero API keys configured.
- **Secrets never committed**: API keys and `DATABASE_URL` values are environment-only
  (`.env`, Render dashboard `sync: false` vars). No key, token, or connection string with
  real credentials may appear in a committed file.

## Development Workflow

- **Spec-driven**: substantive feature work starts from a spec/plan/tasks trail under
  `specs/` (this toolkit) before code, so intent and the MVP line are recorded, not
  reconstructed from memory later.
- **DB-free tests always green**: `tests/backend/` unit tests MUST run without Postgres.
  Tests requiring the database are marked `@pytest.mark.db` and auto-skip (not fail) when
  `DATABASE_URL` is unreachable, so `uv run pytest` never blocks a contributor who hasn't
  started Docker.
- **Contract tests are load-bearing**: `test_sse_events_contract.py` (event names/field
  keys) and the `{answer, citations[], confidence, route_used, sources[]}` response shape
  are treated as API contracts. Changing them requires updating this constitution's
  Principle III note and notifying whoever owns `src/frontend/`.
- **Code review checks constitution compliance**: reviewers verify hybrid retrieval
  (Principle I), unconditional guardrail execution (Principle II), contract conformance
  (Principle III), loud Phase-2 stubs (Principle IV), and confidence-gate integrity
  (Principle V) before approving a merge — not just "does it run."

## Governance

This constitution supersedes ad hoc implementation choices. `docs/architecture/
STRATEGY.md` remains the source of truth for *how* a chosen approach is implemented;
this document states the non-negotiables that no implementation detail may violate.
Amendments require: (1) a written rationale referencing measured eval results or a
genuine scope change, (2) an update to this file with a version bump, (3) a check of
whether `specs/001-researchhub-mvp/*.md` needs a matching update. Complexity that
violates a principle must be justified in the relevant plan's Complexity Tracking table,
not silently introduced.

**Version**: 1.0.0 | **Ratified**: 2026-08-28 | **Last Amended**: 2026-08-28
