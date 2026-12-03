# Data Model: User-Uploaded Paper Ingestion & Scoped Query

Builds on `specs/001-researchhub-mvp/data-model.md`'s `Paper`/`Chunk` entities rather than
replacing them — see `research.md` item 6 for why uploaded papers are rows in the existing
`papers` table rather than a new table. One new Alembic migration
(`0004_paper_upload_scoping.py`) adds the columns below; no new tables.

## `Paper` — new columns

| Field | Type | Notes |
|---|---|---|
| owner_session_id | varchar(64) nullable, indexed | `NULL` = shared seeded corpus (unchanged existing rows). Non-null = the `X-Session-Id` value of the browser session that uploaded it. Never joined against anything except the isolation filter (research.md item 5). |
| upload_status | enum(processing, ready, failed) nullable | `NULL` for seeded rows (the concept doesn't apply to them). Set on insert to `processing`, flipped to `ready` or `failed` by the background ingestion task. |
| status_detail | text nullable | Human-readable detail: filename on success, specific failure reason on failure (FR-005). `NULL` while `processing`. |
| expires_at | timestamp nullable, indexed | `NULL` for seeded rows (never expire). Set to `uploaded_at + 24h` for uploads (FR-015). Indexed to keep the opportunistic sweep (research.md item 7) cheap. |

No change to `title`, `abstract`, `doi`, `arxiv_id`, `citation_count`, `pdf_path`, or any
other existing column — an uploaded paper populates `title` from the PDF's first
plausible heading line (or the original filename if none is found), leaves
`publication_year`/`publication_venue`/`doi`/`arxiv_id`/`citation_count` null (no GROBID
metadata extraction, per `research.md` item 1), and is never linked into `PaperAuthor`,
`PaperKeyword`, or `Citation` rows — those model the shared corpus's curated bibliographic
graph, which uploaded papers don't participate in.

**Composite meaning**:
| owner_session_id | upload_status | Meaning |
|---|---|---|
| NULL | NULL | Seeded shared-corpus paper (existing behavior, unchanged) |
| set | processing | Upload accepted, background ingestion running |
| set | ready | Upload's chunks are embedded and queryable |
| set | failed | Upload failed; `status_detail` has the reason; no chunks exist |

## `Chunk` — no schema change

Uploaded-paper chunks are ordinary `Chunk` rows: `node_type=TEXT` for paragraph-window
prose, `node_type=TABLE` for one row per pdfplumber-extracted table (content = the table
serialized to a row/column text form). `parent_chunk_id` stays null (research.md item 2).
`embedding` populated via the existing `app.services.retrieval.embeddings.embed_text`
(real Azure call or deterministic offline fallback — unchanged). Deleting a `Paper` row
(explicit removal, FR-012, or expiry sweep, FR-015) cascade-deletes its `Chunk` rows via
the existing `ondelete="CASCADE"` FK — no new cleanup code needed.

## Retrieval function signature changes

`app/services/retrieval/vector_retriever.py` and `sql_retriever.py`:

```python
def vector_search_chunks(
    db: Session,
    query_embedding: list[float],
    owner_session_id: str | None,   # NEW, required — research.md item 5
    paper_ids: list[int] | None = None,
    limit: int = 30,
) -> list[tuple[Chunk, float]]: ...
```

Implementation joins `Chunk` → `Paper` and adds
`(Paper.owner_session_id.is_(None)) | (Paper.owner_session_id == owner_session_id)` plus
`(Paper.expires_at.is_(None)) | (Paper.expires_at > func.now())` unconditionally, before
any `paper_ids` narrowing is applied. `keyword_search_chunks` gets the identical two
required parameters and the identical join condition. `candidate_paper_ids` (the HYBRID
SQL pre-filter) gets the same required `owner_session_id` parameter so its output can
never include another session's paper ids in the first place.

`app/routers/query.py` reads `X-Session-Id` from the request header (via a small
`app/dependencies.py` addition, e.g. `SessionId = Annotated[str | None, Header(...)]`)
and threads it through every retrieval call on both the sync and streaming query paths.

**Amendment (2026-09-03)**: during implementation, `resolve_sql_answer()` (the SQL
route's rule-based resolver, `sql_retriever.py`) turned out to need the identical
required `owner_session_id` parameter — it queries `Paper` directly for counts and
fuzzy-title lookups, and an unscoped count ("how many papers...") or title match would
leak another session's upload's existence even though it was never in this doc's
original list of affected functions. Scoped the same way as the others:
`_find_paper_by_fuzzy_title()` and every `Paper` select in `resolve_sql_answer()` now go
through the same `_session_scope_papers()` filter. This is exactly the kind of gap
Principle VI exists to catch — noted here rather than silently expanding scope.

**Amendment (2026-09-03)**: `app/routers/papers.py`'s `GET /api/v1/papers` and
`GET /api/v1/papers/{paper_id}` also needed `Paper.owner_session_id.is_(None)` added —
running the integration test suite surfaced uploaded test papers leaking into the shared
papers-browsing list (caught by `test_papers_sql_routes.py`'s seeded-count assertion
failing). This is a stronger leak than the session-to-session one Principle VI names
directly — an unscoped `papers.py` would show every session's uploads to every visitor,
not just to other sessions. Fixed the same way as everything else in this document:
`owner_session_id IS NULL` required in the query.

## New entity: none

No new SQLAlchemy model — this feature is additive columns on `Paper` plus a new router
module (`app/routers/uploads.py`) and two new real ingestion modules replacing the
`pdf_fallback.py`/`chunking.py` stub bodies (`grobid_client.py` is untouched — still a
stub, per the constitution amendment).

## Request/response contracts (see `contracts/uploads-api.md` for full detail)

`POST /api/v1/uploads` (multipart, `X-Session-Id` header) →
`{paper_id, filename, upload_status: "processing"}` (202 Accepted)

`GET /api/v1/uploads` (`X-Session-Id` header) →
`{items: [{paper_id, filename, upload_status, status_detail, uploaded_at, expires_at}]}`

`DELETE /api/v1/uploads/{paper_id}` (`X-Session-Id` header) → `204 No Content`, or `404`
if that paper doesn't exist *or* isn't owned by the requesting session (indistinguishable
response — see Principle VI: existence of another session's upload must not leak).

`POST /api/v1/query` / `/query/stream` — **unchanged response contract**
(`{answer, citations[], confidence, route_used, sources[]}`, Principle III). Only new
input is the now-required `X-Session-Id` header (defaults to "no uploads for this
request" if absent, so the shared-corpus-only behavior of every existing test/client
continues to work unchanged). `SourceOut` gains no new field — FR-010's "which source"
distinction is carried by `sources[].paper_id` resolving into either a shared-corpus
paper (queryable via existing `GET /api/v1/papers/{paper_id}`) or an uploaded paper
(queryable via new `GET /api/v1/uploads`); the frontend distinguishes the two by checking
which list the id appears in, not by a new backend field — keeps Principle III's locked
contract shape untouched.
