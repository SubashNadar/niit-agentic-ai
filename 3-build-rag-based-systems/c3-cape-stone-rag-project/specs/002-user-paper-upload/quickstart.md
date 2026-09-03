# Quickstart: User-Uploaded Paper Ingestion & Scoped Query

Assumes the base MVP is already runnable — see
`specs/001-researchhub-mvp/quickstart.md` for Postgres/venv/env setup. This file only
covers validating the new upload-and-scoped-query slice, backend-only (no API keys
required — embeddings fall back to the same deterministic offline path as the seeded
corpus).

## 1. Apply the new migration

```bash
cd src/backend
uv run alembic upgrade head
```
Adds `owner_session_id`, `upload_status`, `status_detail`, `expires_at` to `papers`
(`0004_paper_upload_scoping`). Existing seeded rows get all four `NULL` — no behavior
change for them.

## 2. Install the two new dependencies

```bash
uv sync
```
Picks up `pymupdf` and `pdfplumber`, now MVP-real per the constitution v1.1.0 amendment
(`.specify/memory/constitution.md`).

## 3. Run the app

```bash
uv run uvicorn app.main:app --reload --port 8000
```

## 4. Upload a PDF and watch it become queryable

```bash
SID="demo-session-1"

curl -s -X POST localhost:8000/api/v1/uploads \
  -H "X-Session-Id: $SID" \
  -F "file=@/path/to/some-paper.pdf"
# {"paper_id": <id>, "filename": "some-paper.pdf", "upload_status": "processing"}

# poll until ready (background task runs in-process)
curl -s localhost:8000/api/v1/uploads -H "X-Session-Id: $SID"
# {"items": [{"paper_id": <id>, ..., "upload_status": "ready", ...}]}
```

## 5. Ask a question scoped to that upload

```bash
curl -s -X POST localhost:8000/api/v1/query \
  -H "Content-Type: application/json" -H "X-Session-Id: $SID" \
  -d '{"query": "what does this paper report in its results table?"}'
# → {answer, citations: [{..., paper_id: <the uploaded paper_id>, ...}], ...}
```
Citations should reference the uploaded `paper_id`, not one of the seeded 1–6 ids
(unless the answer genuinely also drew on the shared corpus, per FR-010).

## 6. Verify session isolation (the load-bearing guarantee, Principle VI)

```bash
curl -s -X POST localhost:8000/api/v1/query \
  -H "Content-Type: application/json" -H "X-Session-Id: some-other-session" \
  -d '{"query": "what does this paper report in its results table?"}'
# → must NOT cite the paper_id uploaded under $SID; either answers from the shared
#   corpus only, or returns CLARIFY/low-confidence — never leaks session 1's content.

curl -s localhost:8000/api/v1/uploads -H "X-Session-Id: some-other-session"
# {"items": []}   — session 1's upload must not appear here.
```

## 7. Remove an upload

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE \
  "localhost:8000/api/v1/uploads/<id>" -H "X-Session-Id: $SID"
# 204

curl -s localhost:8000/api/v1/uploads -H "X-Session-Id: $SID"
# {"items": []}
```

## 8. Failure-path check (FR-005)

```bash
echo "not a pdf" > /tmp/not-a-pdf.pdf
curl -s -X POST localhost:8000/api/v1/uploads \
  -H "X-Session-Id: $SID" -F "file=@/tmp/not-a-pdf.pdf"
# → 415 or a "failed" status with a specific status_detail, never a silent empty success
```

## Tests

```bash
uv run pytest                              # DB-free unit tests: parsing/chunking helpers
docker compose up -d postgres
uv run pytest                              # + @pytest.mark.db isolation/integration tests
```
The isolation guarantee (step 6) is the one integration test that must exist and pass
before this feature is considered done — it's the direct test of Constitution
Principle VI.
