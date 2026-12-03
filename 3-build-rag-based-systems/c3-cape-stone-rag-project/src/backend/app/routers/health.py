"""GET /health — used by Docker/Render healthchecks and the plan's verification step."""

import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.dependencies import DbSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: DbSession) -> dict:
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:  # noqa: BLE001 - health check must report, never 500
        logger.warning("Health check DB ping failed", exc_info=True)
        db_status = "unreachable"
    return {"status": "ok", "db": db_status}
