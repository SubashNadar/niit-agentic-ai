# API Contract: Uploads

New router: `app/routers/uploads.py`, mounted at `/api/v1/uploads`. All three endpoints
require an `X-Session-Id` header (a client-generated opaque string, `research.md` item 3).

## `POST /api/v1/uploads`

Multipart form upload, one file per request (`file: UploadFile`).

**Request**: `Content-Type: multipart/form-data`, field `file` = a single PDF.
Header: `X-Session-Id: <string>` (required — `400` if missing).

**Validation, in order** (FR-013, FR-014):
1. Content-type/extension must indicate PDF → else `415 Unsupported Media Type`.
2. File size ≤ 20 MB → else `413 Payload Too Large`.
3. Requesting session's non-expired upload count < 10 → else `429 Too Many Requests`
   with a message naming the 10-file cap.

**Response `202 Accepted`**:
```json
{"paper_id": 1042, "filename": "attention-is-all-you-need.pdf", "upload_status": "processing"}
```
`paper_id` is immediately usable in `GET /api/v1/uploads` to poll status. Parsing/
chunking/embedding runs via `BackgroundTasks` after the response is sent
(`research.md` item 4).

## `GET /api/v1/uploads`

Header: `X-Session-Id: <string>` (required — `400` if missing; a session with no
uploads yet gets `{"items": []}`, not an error).

**Response `200 OK`**:
```json
{
  "items": [
    {
      "paper_id": 1042,
      "filename": "attention-is-all-you-need.pdf",
      "upload_status": "ready",
      "status_detail": null,
      "uploaded_at": "2026-09-02T10:15:00Z",
      "expires_at": "2026-09-03T10:15:00Z"
    },
    {
      "paper_id": 1043,
      "filename": "scanned-notes.pdf",
      "upload_status": "failed",
      "status_detail": "No extractable text layer found (scanned image PDF).",
      "uploaded_at": "2026-09-02T10:16:00Z",
      "expires_at": "2026-09-03T10:16:00Z"
    }
  ]
}
```
Only shows papers owned by the requesting session (Principle VI) that haven't yet
expired — an expired upload simply stops appearing (FR-015), no separate "expired"
status needed since expiry is enforced at read time (`research.md` item 7).

## `DELETE /api/v1/uploads/{paper_id}`

Header: `X-Session-Id: <string>` (required — `400` if missing).

**Response**: `204 No Content` on success. `404 Not Found` if `paper_id` doesn't exist,
belongs to the shared seeded corpus, or belongs to a different session — all three cases
return the identical `404` body so a caller cannot distinguish "doesn't exist" from
"exists but isn't yours" (Principle VI: existence must not leak across sessions).

Cascade-deletes the paper's `Chunk` rows via the existing FK (no separate chunk-delete
call needed).

## Changed contract: query endpoints

`POST /api/v1/query` and `POST /api/v1/query/stream` — **response shape unchanged**
(Principle III still holds exactly). New optional header `X-Session-Id`; when absent,
behaves exactly as it does today (shared corpus only, matching every existing test).
When present, retrieval additionally considers that session's `ready`, non-expired
uploaded papers, per the mandatory isolation filter in `data-model.md`.
