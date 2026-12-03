"""Response schema for GET /api/v1/usage — specs/004-graphite-workspace-redesign
contracts/usage-api.md, data-model.md's Usage Snapshot section.
"""

from pydantic import BaseModel


class UsageSnapshot(BaseModel):
    documents_indexed: int
    documents_by_status: dict[str, int]
    queries_last_24h: int
    queries_last_7d: int
    queries_by_route: dict[str, int]
    avg_confidence_last_7d: float | None
    open_escalations: int
    resolved_escalations: int
