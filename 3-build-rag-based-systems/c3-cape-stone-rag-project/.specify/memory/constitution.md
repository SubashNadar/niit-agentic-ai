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

**Amendment (v1.2.0, specs/003-auth0-access-tier)**: `QueryResponse` gains one additive
field, `answer_mode: "full_ai" | "fallback"` (mirrored in the SSE `done` event), stating
which generation path produced the answer. This is the coordinated, versioned change the
paragraph above anticipates — additive and optional-to-consume, so existing frontend code
reading the prior fields is unaffected. No other field, and no route label, changes shape.

**Amendment (v1.4.0, specs/004-graphite-workspace-redesign)**: `QueryResponse` gains a
second additive field, `guardrails: list[GuardrailResult]` (mirrored in the SSE `done`
event), carrying the pass/fail/detail outcome of every built-in guardrail plus every
enabled user-created Guard (Principle IX) evaluated against that answer. Same shape of
change as the `answer_mode` amendment above: additive, optional-to-consume, no existing
field renamed or removed.

### IV. Phase-2 Stubs Are Loud, Never Silent No-Ops
Any capability explicitly deferred to Phase 2 (GROBID structural parsing, SPECTER2
embeddings, cross-encoder rerank, MCP client, ragas/langfuse eval, Celery/RQ workers —
see the MVP-real vs Phase-2-stub table) MUST exist as a real Python module with a real
function signature that raises `NotImplementedError` with a docstring pointing at the
relevant `docs/architecture/STRATEGY.md` section. It MUST NOT be wired into any live
route, and it MUST NOT silently return an empty/default result that could be mistaken for
a working feature. A reviewer reading the stub alone must understand exactly what is
missing and where the design decision for the real version lives.

**Amendment (v1.1.0, specs/002-user-paper-upload)**: PyMuPDF/pdfplumber-based text and
table extraction, and a flat (non-hierarchical, non-GROBID-section) chunker, are now real
and wired into the user-upload route (`POST /api/v1/uploads`) as scoped by
`specs/002-user-paper-upload/plan.md` — this is a deliberate, documented graduation of
exactly those two stub modules from Phase-2 to MVP-real, not a silent scope change.
GROBID structural parsing itself (title/author/section-tree/bibliography extraction,
hierarchical parent/child chunking) remains an unwired Phase-2 stub — user uploads are
processed via the PyMuPDF+pdfplumber path only, never GROBID. SPECTER2 embeddings,
cross-encoder rerank, MCP client, ragas/langfuse eval, and Celery/RQ workers are
untouched by this amendment and remain loud, unwired stubs under the original rule above.

### V. Confidence Gates Prevent Confidently Wrong Answers
The routing classifier's confidence gate (`confidence < 0.6` → force `CLARIFY`, STRATEGY
§4) and the guardrail pipeline's escalation trigger (STRATEGY §7) are safety mechanisms,
not tunable knobs to raise "success rate." The system MUST ask a clarifying question or
escalate to a human rather than silently guess on low-confidence routing or unverified
citations. Any change to these thresholds requires a documented rationale tied to
measured eval results, never a blanket relaxation to make more queries "succeed."

### VI. Session-Scoped Content Isolation Is Structural, Not Optional
*(Added v1.1.0, specs/002-user-paper-upload)* Any retrieval code path that can return
session-owned content (e.g., user-uploaded papers, as opposed to the shared seeded
corpus) MUST enforce the owning-session filter as a mandatory parameter baked into the
query itself — never an optional flag a caller can forget to pass, and never a
post-retrieval filter applied after the fact. A request from session A MUST be
structurally incapable of retrieving, citing, or listing session B's content. This is the
same category of non-negotiable as Principle I (hybrid retrieval is never single-mode):
a missing filter here is a privacy violation, not a performance shortcut worth allowing
"just this once."

### VII. AI-Cost Gating Fails Open, Never Fails Closed On Error
*(Added v1.2.0, specs/003-auth0-access-tier)* Any mechanism that gates the real
LLM-backed path behind a permission check (identity-provider token verification, JWKS
lookup, claim inspection) MUST resolve to "use the offline fallback" on every failure
mode — missing credential, invalid/expired/tampered credential, identity-provider
unreachable or slow, or any unexpected exception in the verification path itself. It MUST
NEVER resolve a verification failure into an HTTP error response, a hang, or a denied
request, and it MUST NEVER resolve an unverifiable credential into granted access either
— both directions of failure are forbidden, not just one. A missing or broken permission
check degrades the answer, it does not break the request. This is the same category of
non-negotiable as Principle VI: the correct behavior on an edge case is not a judgment
call left to the implementation, it is fixed by this principle.

### VIII. Observability Is a Side-Channel, Never a Gate
*(Added v1.3.0)* Langfuse tracing, prompt-management fetches, cost/usage recording, and
faithfulness-score reporting MUST follow the same optional/offline-safe pattern as Azure
OpenAI: unset credentials or an unreachable Langfuse host degrade to "no tracing," never
to a failed, slowed, or blocked request. Faithfulness scores pushed to Langfuse MUST be
derived from this project's own citation-grounding guardrail result (Principle II) — never
from Langfuse's own LLM-judge evaluation templates as a second, competing definition of
"faithful." A prompt fetched from Langfuse Prompt Management MUST have a local hardcoded
fallback constant so an unreachable Langfuse host cannot break generation, matching the
existing dual-path shape of the reranker (Principle IV) and citation-grounding guardrail.

### IX. Data-Ownership Gates Fail Closed, Never Open
*(Added v1.4.0, specs/004-graphite-workspace-redesign)* Any endpoint whose entire purpose
is a specific user's private data (this feature's Skills, Guards, and their attachment/
evaluation) MUST require genuine authentication and MUST reject every unverifiable
request with `401` — missing token, malformed/expired/tampered token, wrong audience/
issuer, or JWKS unreachable all resolve to "rejected," never to "proceed unscoped." This
is the deliberate opposite of Principle VII, which governs a different gate (the
AI-generation cost/permission check) for a different reason: a missing permission there
degrades an answer's quality, not its privacy. A future feature MUST NOT conflate the
two — gating AI cost fails open; gating private data fails closed. Ownership itself is
still enforced the Principle VI way: as a mandatory query filter baked into every read/
write, never a post-fetch filter, just keyed on the authenticated identity this principle
establishes rather than on `X-Session-Id`.

## Technology & Scope Constraints

- **Stack is locked**: FastAPI + SQLAlchemy 2.0 + Alembic + Postgres/pgvector on the
  backend (Python 3.12 via `uv`), Next.js 15 App Router + TypeScript + Tailwind on the
  frontend. Do not introduce a second ORM, a second migration tool, or a second frontend
  framework without a constitution amendment.
- **MVP dependency boundary is explicit**: `sentence-transformers`/SPECTER2 adapters,
  `cohere`/`FlagEmbedding`, `ragas`, `celery`/`rq`+`redis`, `grobid-client-python` are
  Phase-2 dependencies and MUST NOT be added to `src/backend/pyproject.toml` in this pass,
  even transitively via a convenience package — they exist only as documented Phase-2 stub
  signatures per Principle IV. `pymupdf` and `pdfplumber` were moved off this list in
  v1.1.0 (see Principle IV amendment) and are MVP-real dependencies scoped specifically to
  the user-upload ingestion path — they MUST NOT be used to re-implement GROBID's
  structural/bibliography parsing, only per-page text and table extraction for
  `specs/002-user-paper-upload`. `langfuse` was moved off this list in v1.3.0 (see
  Principle IV amendment) and is an MVP-real dependency scoped to observability/cost/
  faithfulness-score reporting — it MUST follow the same optional/offline-safe pattern as
  Azure OpenAI (Principle VIII): unset `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` means
  every tracing/prompt-fetch/scoring call is a no-op and `/query` behaves identically.
  `ragas` remains forbidden — the custom eval harness (`app/eval/`) is unaffected by this
  amendment and is not replaced by Langfuse's own evaluation features.
- **Background processing stays dependency-free**: user-upload ingestion (parse → chunk →
  embed) MUST run via FastAPI/Starlette's built-in `BackgroundTasks`, not a new task-queue
  dependency — Celery/RQ remain forbidden by the rule above.
- **Offline-safe by default**: every code path MUST detect a missing
  `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` and fall back to a documented,
  clearly-labeled offline behavior (keyword-based routing classification, a stub token
  stream, a deterministic fallback embedding) rather than crashing. The system must be
  runnable and testable end-to-end with zero API keys configured.
- **Secrets never committed**: API keys and `DATABASE_URL` values are environment-only
  (`.env`, Render dashboard `sync: false` vars). No key, token, or connection string with
  real credentials may appear in a committed file.
- **Auth0 is optional, like Azure OpenAI**: `AUTH0_DOMAIN`/`AUTH0_AUDIENCE`/
  `AUTH0_REQUIRED_PERMISSION` follow the same offline-safe pattern as the Azure OpenAI
  variables above — when unset, the AI-access permission check simply never grants
  access (everyone gets the fallback path; see Principle VII), it MUST NOT crash startup
  or any request. Verifying an Auth0 token (JWKS fetch, signature/claim check) MUST run
  under a short bounded timeout so an identity-provider outage cannot stall a request.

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
  (Principle III), loud Phase-2 stubs (Principle IV), confidence-gate integrity
  (Principle V), session-content isolation (Principle VI), fail-open AI-cost gating
  (Principle VII), observability-as-side-channel (Principle VIII), and fail-closed
  data-ownership gating (Principle IX) before approving a merge — not just "does it run."

## Governance

This constitution supersedes ad hoc implementation choices. `docs/architecture/
STRATEGY.md` remains the source of truth for *how* a chosen approach is implemented;
this document states the non-negotiables that no implementation detail may violate.
Amendments require: (1) a written rationale referencing measured eval results or a
genuine scope change, (2) an update to this file with a version bump, (3) a check of
whether the relevant `specs/*/*.md` needs a matching update. Complexity that violates a
principle must be justified in the relevant plan's Complexity Tracking table, not
silently introduced.

### Amendment history

- **v1.1.0** (2026-09-02, `specs/002-user-paper-upload`): Genuine scope change — the
  project gained a real user-upload ingestion path. Graduated PyMuPDF/pdfplumber from
  forbidden Phase-2 dependencies to MVP-real, scoped narrowly to page text + table
  extraction for uploaded PDFs (GROBID structural parsing stays a Phase-2 stub).
  Reworded Principle IV to name this carve-out explicitly. Added Principle VI (session
  content isolation is structural). Added a dependency-free background-processing rule
  (FastAPI `BackgroundTasks`, not Celery/RQ) to the scope constraints.
- **v1.2.0** (2026-09-02, `specs/003-auth0-access-tier`): Genuine scope change — the
  project gained an Auth0-gated AI-cost tier (permitted users get real LLM-backed
  answers, everyone else gets the existing offline fallback, never an error/block).
  Added an additive `answer_mode` field to the query response contract (Principle III
  amendment). Added Principle VII (AI-cost gating fails open on every error mode, never
  fails closed into a block). Added Auth0 env vars to the offline-safe-by-default scope
  constraint, following the same optional/non-crashing pattern as Azure OpenAI.
- **v1.3.0** (2026-09-05, langfuse observability): Genuine scope change — the project
  gained real production observability: Langfuse tracing across the pipeline stages,
  prompt management for the generation system prompt (with a local hardcoded fallback),
  token-usage-based cost recording, and faithfulness scores reported from the existing
  citation-grounding guardrail result. Graduated `langfuse` from forbidden Phase-2
  dependency to MVP-real, scoped to observability/cost/faithfulness-reporting only (not a
  replacement for the custom eval harness, and not a second faithfulness definition via
  Langfuse's own judge templates). Added Principle VIII (observability is a side-channel,
  never a gate — same optional/offline-safe pattern as Azure OpenAI). `ragas` remains a
  forbidden dependency.
- **v1.4.0** (2026-09-09, `specs/004-graphite-workspace-redesign`): Genuine scope
  change — the project gained its first per-user private data (Skills, user-created
  Guards) and, with it, its first real authentication requirement. Added Principle IX
  (data-ownership gates fail closed, never open — the deliberate opposite of Principle
  VII's fail-open AI-cost gate, scoped to a different concern). Added a second additive
  `guardrails` field to the query response contract (Principle III amendment), carrying
  built-in-guardrail and user-Guard evaluation results together.

**Version**: 1.4.0 | **Ratified**: 2026-08-28 | **Last Amended**: 2026-09-09
