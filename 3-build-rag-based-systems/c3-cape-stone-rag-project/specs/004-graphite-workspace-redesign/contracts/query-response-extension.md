# API Contract: Query Request/Response Extensions

Two existing endpoints (`POST /api/v1/query`, `POST /api/v1/query/stream`) gain additive
request and response fields. No existing field is renamed, removed, or reshaped —
consumers that ignore the new fields see identical behavior to today, matching the
`answer_mode` precedent (Constitution Principle III, v1.2.0).

## Request: `QueryRequest` gains two optional fields

```json
{
  "query": "...",
  "conversation": [...],
  "skill_ids": ["..."],
  "guard_ids": ["..."]
}
```

- `skill_ids` (default `[]`): ids of the requesting user's own Skills currently attached
  to this chat (frontend-tracked — see `data-model.md`'s Attachment section). The backend
  re-resolves these against `CurrentUser`'s own rows and silently ignores any id that
  doesn't exist, is disabled, or belongs to someone else (never trusts client-supplied
  instruction text directly).
- `guard_ids` (default `[]`): same resolution rules, for the user's own enabled Guards to
  evaluate against this answer, in addition to the four built-in guardrails.
- Both fields require `CurrentUser` to resolve to anything — if the request has no valid
  token, both are treated as empty (an anonymous/offline query behaves exactly as it does
  today; Skills/Guards simply don't apply without a signed-in owner).

## Response: `QueryResponse` gains one additive field

```json
{
  "answer": "...",
  "citations": [...],
  "confidence": 0.82,
  "route_used": "RAG",
  "sources": [...],
  "answer_mode": "full_ai",
  "guardrails": [
    {"name": "citation_grounding", "passed": true, "detail": "0/2 citations unverified"},
    {"name": "Never speculate about funding", "passed": false, "detail": "..."}
  ]
}
```

`guardrails` is `PipelineResult.results` verbatim (`app/schemas/guardrail.py`,
unchanged shape) — the four built-in guardrails always present, plus one entry per
enabled Guard that was evaluated (named by the Guard's own `name`).

## Changed `done` SSE event

```
event: done
data: {"final_confidence": 0.82, "answer_mode": "full_ai", "context_tokens": 2450, "guardrails": [...]}
```

Same `guardrails` array as above, added to `DoneEvent`.

## Frontend responsibility (not a backend contract, noted for completeness)

The chat dock's Guards tab renders `guardrails` directly — no separate fetch. The
Sources/Retrieval/Context tabs continue to be fed by the existing `sources`,
`citations`, and `context_tokens` data already available today; only the Guards tab is
new.
