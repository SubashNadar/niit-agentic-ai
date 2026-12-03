# Phase 0 Research: User-Uploaded Paper Ingestion & Scoped Query

All unknowns below are resolved; none carry forward as `NEEDS CLARIFICATION`.

## 1. PDF parsing approach

**Decision**: PyMuPDF (`fitz`) for per-page text extraction, `pdfplumber` for per-page
table extraction. No GROBID.

**Rationale**: STRATEGY.md §1 designs GROBID as the primary structural parser with
PyMuPDF/pdfplumber as a fallback path for scanned/malformed PDFs and for tables/images.
GROBID requires standing up a multi-GB Docker service (already gated behind the
`ingestion` compose profile, unused by any MVP code) purely to get title/author/section-
tree/bibliography structure this feature doesn't need — an uploaded paper's "author" and
"bibliography" metadata isn't exposed anywhere in this feature's requirements (FR-001–015
never call for it). What the spec does require — readable text including table content
(FR-002) — is exactly PyMuPDF + pdfplumber's job. Standing up GROBID for this feature
would be infrastructure cost with no requirement driving it.

**Alternatives considered**:
- *GROBID primary, PyMuPDF fallback (full STRATEGY.md §1 pipeline)*: rejected for this
  feature — no requirement needs section-tree/bibliography structure, and it triples the
  infra/ops surface (Docker service, TEI XML parsing, dedicated failure handling) for no
  observable benefit to the user stories in scope.
- *pypdf only (no pdfplumber)*: rejected — pypdf's table handling is unreliable
  (concatenates cells into ambiguous strings), and FR-002/SC-002 explicitly require
  tabular facts to be answerable, which needs pdfplumber's row/column structure.

## 2. Chunking for uploaded documents

**Decision**: Flat (non-hierarchical) chunking — one `TEXT` chunk per ~300–500 token
paragraph-window (15% overlap, never splitting mid-sentence, per STRATEGY.md §2's size
rule) per page group, plus one `TABLE` chunk per pdfplumber-extracted table (content =
the table serialized as a Markdown-style row/column string so embeddings and full-text
search both see the cell values as text). `parent_chunk_id` stays null — same pattern the
existing seed data already uses for `ABSTRACT` chunks.

**Rationale**: STRATEGY.md §2's hierarchical parent/child chunking is built around GROBID
section boundaries (§1's decision above rules GROBID out for this feature). Reusing the
existing `NodeType.TEXT`/`NodeType.TABLE` enum values and the existing flat-chunk pattern
means zero schema change to the `chunks` table and zero change to the retrieval functions'
row shape — `vector_search_chunks`/`keyword_search_chunks` already operate on `Chunk` rows
regardless of `parent_chunk_id` population.

**Alternatives considered**:
- *Fixed-size token windows ignoring paragraph boundaries*: rejected — STRATEGY.md §2
  explicitly calls this "the single most common cause of bad academic RAG" (splits a
  claim from its justification); the paragraph-boundary rule is cheap to keep even without
  GROBID sections.
- *Hierarchical parent/child via naive heuristic section detection (e.g., font-size
  headers)*: rejected as unjustified complexity for this pass — no user story requires
  parent-section context assembly; can be revisited if eval shows the flat chunks losing
  needed context.

## 3. Session identity (no login system exists)

**Decision**: An opaque UUID generated client-side on first visit, persisted in
`localStorage`, and sent by the frontend as a custom request header (`X-Session-Id`) on
every upload/query/list/delete call touching uploaded papers.

**Rationale**: The app already calls the backend directly from the browser with no proxy
(CLAUDE.md: "no proxy route, so Vercel function duration limits don't apply"), across
origins in production (Vercel → Render). A custom header avoids the cross-origin cookie
complexity (`SameSite`, `credentials: 'include'`, CORS `Access-Control-Allow-Credentials`)
a server-set session cookie would introduce, and matches FR-006/007's requirement
("browser session" scoping) without implying any server-side session store beyond the
`owner_session_id` column itself — the header value *is* the session id, nothing to look
up or expire server-side beyond the papers it owns.

**Alternatives considered**:
- *Server-set `Set-Cookie` session*: rejected — adds CORS/cookie configuration surface
  for cross-origin dev+prod (localhost:3000 → localhost:8000, and the real Vercel/Render
  domains) for no benefit over a client-generated id, since there's no server session
  state to protect beyond what `owner_session_id` already scopes.

## 4. Background processing (no Celery/RQ allowed)

**Decision**: FastAPI/Starlette's built-in `BackgroundTasks` runs parse → chunk → embed
→ persist after the upload endpoint immediately returns `202 Accepted` with the new
paper's id and `upload_status="processing"`.

**Rationale**: Constitution's Technology & Scope Constraints forbid `celery`/`rq`+`redis`
as Phase-2 dependencies. `BackgroundTasks` ships with FastAPI already (no new
dependency), runs in the same process, and is sufficient at this feature's scale (FR-014:
≤10 uploads/session, ≤20MB/file) — matches SC-001's 2-minute budget without needing a
distributed queue. Documented as a new scope-constraint bullet in the constitution
amendment so it isn't silently reached for later.

**Alternatives considered**:
- *Synchronous processing in the request*: rejected — a multi-page PDF's parse+embed
  time would block the HTTP request well past typical client/proxy timeouts, and FR-004's
  "processing/ready/failed" status model implies asynchrony.
- *`asyncio.create_task` fire-and-forget*: rejected in favor of `BackgroundTasks` — the
  latter is the FastAPI-idiomatic version of the same mechanism and is already scoped to
  the request/response lifecycle Starlette manages, with no meaningful capability
  difference at this scale.

## 5. Session-scoped retrieval isolation

**Decision**: Add an `owner_session_id: str | None` parameter to
`vector_search_chunks`/`keyword_search_chunks` that is **required at every call site**
(not optional-with-a-safe-default) and is compiled into the SQL `WHERE` clause as a join
against `Paper.owner_session_id IS NULL OR Paper.owner_session_id = :owner_session_id` —
i.e., "shared corpus, or mine." Every route that can trigger retrieval (`RAG`, `HYBRID`,
and the SQL route's metadata lookups) resolves and passes the requesting session's id.

**Rationale**: Constitution Principle VI (added by this feature) requires this filter be
structural, not an optional flag. The existing `paper_ids: list[int] | None` parameter on
these functions is caller-supplied and easy to omit (the RAG route currently always
passes `None`, meaning "search everything") — adding session scoping as a *second,
always-required* parameter, distinct from the optional HYBRID `paper_ids` narrowing,
means there is no code path that can accidentally search across sessions.

**Alternatives considered**:
- *Filter uploaded papers out of results after retrieval*: rejected — a post-hoc filter
  is exactly the "optional flag a caller can forget" pattern Principle VI exists to rule
  out, and it wastes ANN/full-text ranking slots on rows that will be discarded.
- *Separate `chunks` table per session*: rejected — massive schema/ops complexity for no
  benefit over a `WHERE` clause at this scale.

## 6. Data model shape (extend `papers` vs. a new table)

**Decision**: Add nullable columns to the existing `papers` table
(`owner_session_id`, `upload_status`, `status_detail`, `expires_at`) rather than a
separate `uploaded_papers` table.

**Rationale**: `Chunk.paper_id` already has a single `ForeignKey("papers.paper_id")`.
Reusing `papers` means the entire existing retrieval/routing/guardrail/streaming
pipeline (already real, already tested) operates on uploaded papers with zero code
change beyond the new session filter (research item 5) — an uploaded paper is a `Paper`
row like any other, just one with `owner_session_id` set and (until ready) an
`upload_status`. Seeded papers get these columns `NULL`, preserving their existing
semantics untouched.

**Alternatives considered**:
- *Separate `uploaded_papers` + a second FK on `Chunk`*: rejected — would require
  `Chunk.paper_id` to become nullable, a second nullable FK, a `CHECK` constraint that
  exactly one is set, and every retrieval/routing function to branch on which table a
  chunk belongs to. Strictly more complexity for the same outcome.

## 7. Expiry enforcement (no scheduler dependency)

**Decision**: Two mechanisms, both dependency-free: (a) every read path that can surface
uploaded papers (list, retrieval, SQL metadata lookups) filters
`expires_at IS NULL OR expires_at > now()` as part of the same mandatory session-scoping
clause from item 5; (b) a best-effort sweep (`DELETE FROM papers WHERE owner_session_id
IS NOT NULL AND expires_at <= now()`) runs opportunistically at the start of every upload
request (cheap, bounded, self-healing — no cron/scheduler needed).

**Rationale**: Matches FR-015 ("immediately excluded... without requiring the user to
take any action") without a new dependency. Read-time filtering makes correctness
independent of whether the sweep has run recently; the sweep just reclaims storage.

**Alternatives considered**:
- *APScheduler / cron-style background loop*: rejected — unnecessary dependency and
  process-lifecycle complexity (must survive `--reload` dev restarts, multiple Render
  instances double-running the sweep, etc.) for a bound the read-time filter already
  guarantees on its own.
