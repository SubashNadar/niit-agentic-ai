"""Shared pytest fixtures for tests/backend/.

Tests marked `@pytest.mark.db` require a reachable Postgres (via DATABASE_URL) and are
auto-skipped — not failed — when it isn't available, so `uv run pytest` is always green
for a contributor who hasn't run `docker compose up -d postgres` yet. Full coverage,
including these, runs once Postgres is up.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "backend"))


def _db_reachable() -> bool:
    try:
        from sqlalchemy import create_engine, text

        from app.config import get_settings

        engine = create_engine(get_settings().database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:  # noqa: BLE001 - any connection failure means "not reachable"
        return False


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if _db_reachable():
        return
    skip_db = pytest.mark.skip(reason="DATABASE_URL not reachable — start with `docker compose up -d postgres`")
    for item in items:
        if "db" in item.keywords:
            item.add_marker(skip_db)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "db: requires a reachable Postgres database")


@pytest.fixture
def db_session():
    """Yields a real DB session; only usable in tests already marked @pytest.mark.db
    (which are skipped above when Postgres isn't reachable, so this fixture never runs
    against a dead connection).
    """
    from app.db.base import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
