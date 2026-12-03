# API Contract: Usage

## `GET /api/v1/usage`

No auth required (workspace-wide, not per-user — see `data-model.md`'s Usage Snapshot
section and `research.md` #5). Always real, computed from `papers`/`query_logs`/
`escalations` at request time; empty/zero fields when a workspace has no activity yet
(never sample or placeholder data, per spec Edge Cases).

```json
{
  "documents_indexed": 6,
  "documents_by_status": {"ready": 6, "processing": 0, "failed": 3},
  "queries_last_24h": 12,
  "queries_last_7d": 84,
  "queries_by_route": {"RAG": 50, "SQL": 20, "HYBRID": 10, "CLARIFY": 4},
  "avg_confidence_last_7d": 0.81,
  "open_escalations": 2,
  "resolved_escalations": 9
}
```
