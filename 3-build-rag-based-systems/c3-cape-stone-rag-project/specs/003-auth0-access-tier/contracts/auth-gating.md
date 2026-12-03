# API Contract: AI Access Gating

No new endpoints. Two existing endpoints change: a new optional request header, and one
additive response/event field.

## `POST /api/v1/query` and `POST /api/v1/query/stream`

**New optional header**: `Authorization: Bearer <auth0-access-token>`

- **Absent** → treated as no permission (never an error) → `answer_mode: "fallback"`.
- **Present, valid, and carries `access:llm`** → `answer_mode: "full_ai"` (subject to
  Azure OpenAI actually being configured — see `research.md` item 6).
- **Present but invalid/expired/malformed, or valid but missing the permission** →
  identical to absent: `answer_mode: "fallback"`. The response is indistinguishable in
  shape from the "not logged in" case — no error status, no different body shape, nothing
  that would let a caller distinguish "you tried and failed" from "you didn't try" (this
  is deliberate: Principle VII forbids treating verification failure as anything other
  than "use the fallback").

**Changed response body** (`POST /api/v1/query`):
```json
{
  "answer": "...",
  "citations": [...],
  "confidence": 0.82,
  "route_used": "RAG",
  "sources": [...],
  "answer_mode": "full_ai"
}
```
`answer_mode` is the only addition; every other field is unchanged from
`specs/001-researchhub-mvp/data-model.md`.

**Changed `done` SSE event** (`POST /api/v1/query/stream`):
```
event: done
data: {"final_confidence": 0.82, "answer_mode": "full_ai"}
```

## Unchanged endpoints

`GET /api/v1/papers`, `GET /api/v1/papers/{id}`, and the `specs/002-user-paper-upload`
upload endpoints do not read the `Authorization` header and are not gated — read-only
browsing and a user's own uploads remain available to everyone regardless of AI
permission, per this feature's Assumptions.

## Frontend responsibility (not a backend contract, noted for completeness)

The frontend attaches `Authorization: Bearer <token>` to `postQuery`/`postQueryStream`
calls only when `@auth0/auth0-react`'s `isAuthenticated` is true, fetching a fresh token
via `getAccessTokenSilently()` before each call (handles token refresh transparently — no
manual expiry handling needed client-side). When not authenticated, the header is simply
omitted — the backend's fail-open behavior means there is no special "logged out" request
shape to construct.
