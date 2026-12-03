"""Write one QueryLog row per request — specs/004-graphite-workspace-redesign
research.md #5. `QueryLog` (app/db/models/query_log.py) existed since the MVP but was
never instantiated anywhere; this is the point where that changes, backing the Usage
page's query-volume figures with real data instead of an always-empty table.
"""

from sqlalchemy.orm import Session

from app.db.models.query_log import QueryLog, RouteType
from app.schemas.guardrail import GuardrailResult


def record_query_log(
    db: Session,
    *,
    owner_id: str | None,
    query_text: str,
    route: str,
    confidence: float | None,
    latency_ms: int,
    retrieved_count: int = 0,
    context_tokens: int = 0,
    guardrail_results: list[GuardrailResult] | None = None,
) -> None:
    guardrail_results = guardrail_results or []
    entities = {
        "retrieved": retrieved_count,
        "context_tokens": context_tokens,
        "guardrails_passed": sum(1 for r in guardrail_results if r.passed),
        "guardrails_failed": sum(1 for r in guardrail_results if not r.passed),
    }
    db.add(
        QueryLog(
            owner_id=owner_id,
            query_text=query_text,
            route=RouteType(route),
            confidence=confidence,
            entities=entities,
            latency_ms=latency_ms,
        )
    )
    db.commit()
