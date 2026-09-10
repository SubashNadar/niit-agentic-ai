"""GET /api/v1/usage — specs/004-graphite-workspace-redesign contracts/usage-api.md.

No auth required (workspace-wide, not per-user — data-model.md's Usage Snapshot
section). Always computed from `papers`/`query_logs`/`escalations` at request time; a
workspace with no activity yet gets real zeros, never sample/placeholder data.
"""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app.db.models.escalation import Escalation, EscalationStatus
from app.db.models.paper import Paper, UploadStatus
from app.db.models.query_log import QueryLog
from app.dependencies import DbSession
from app.schemas.usage import UsageSnapshot

router = APIRouter(prefix="/api/v1/usage", tags=["usage"])


@router.get("", response_model=UsageSnapshot)
def get_usage(db: DbSession) -> UsageSnapshot:
    now = datetime.now(UTC)

    # Seeded shared-corpus papers have a NULL upload_status (never went through the
    # upload pipeline at all — see app/db/models/paper.py) but are indexed and
    # queryable from day one, so they count as "indexed" alongside ready uploads.
    documents_indexed = db.execute(
        select(func.count())
        .select_from(Paper)
        .where((Paper.upload_status.is_(None)) | (Paper.upload_status == UploadStatus.ready))
    ).scalar_one()

    status_rows = db.execute(
        select(Paper.upload_status, func.count()).group_by(Paper.upload_status)
    ).all()
    documents_by_status = {
        (status.value if status else "seeded"): count for status, count in status_rows
    }

    queries_last_24h = db.execute(
        select(func.count())
        .select_from(QueryLog)
        .where(QueryLog.created_at >= now - timedelta(hours=24))
    ).scalar_one()

    queries_last_7d = db.execute(
        select(func.count())
        .select_from(QueryLog)
        .where(QueryLog.created_at >= now - timedelta(days=7))
    ).scalar_one()

    route_rows = db.execute(
        select(QueryLog.route, func.count())
        .where(QueryLog.created_at >= now - timedelta(days=7))
        .group_by(QueryLog.route)
    ).all()
    queries_by_route = {route.value: count for route, count in route_rows}

    avg_confidence_last_7d = db.execute(
        select(func.avg(QueryLog.confidence)).where(
            QueryLog.created_at >= now - timedelta(days=7)
        )
    ).scalar_one()

    open_escalations = db.execute(
        select(func.count())
        .select_from(Escalation)
        .where(Escalation.status != EscalationStatus.resolved)
    ).scalar_one()

    resolved_escalations = db.execute(
        select(func.count())
        .select_from(Escalation)
        .where(Escalation.status == EscalationStatus.resolved)
    ).scalar_one()

    return UsageSnapshot(
        documents_indexed=documents_indexed,
        documents_by_status=documents_by_status,
        queries_last_24h=queries_last_24h,
        queries_last_7d=queries_last_7d,
        queries_by_route=queries_by_route,
        avg_confidence_last_7d=(
            round(float(avg_confidence_last_7d), 4) if avg_confidence_last_7d is not None else None
        ),
        open_escalations=open_escalations,
        resolved_escalations=resolved_escalations,
    )
