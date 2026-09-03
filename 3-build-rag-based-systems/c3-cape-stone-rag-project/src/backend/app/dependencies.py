"""FastAPI dependency providers."""

import logging
from collections.abc import Generator
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header
from jwt import PyJWKClient
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.base import get_session

logger = logging.getLogger(__name__)


def get_db() -> Generator[Session, None, None]:
    yield from get_session()


DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

# specs/002-user-paper-upload: the browser-generated session id scoping uploaded papers
# and query retrieval to their owner (Constitution Principle VI). Optional — absent
# simply means "no uploads for this request," matching the existing shared-corpus-only
# behavior of every client that predates this feature.
SessionId = Annotated[str | None, Header(alias="X-Session-Id")]


@lru_cache
def _jwks_client(domain: str, timeout_seconds: float) -> PyJWKClient:
    """One cached PyJWKClient per (domain, timeout) — reused across requests so the
    JWKS document is fetched once per process (PyJWKClient's own `cache_keys=True`),
    not on every request.
    """
    return PyJWKClient(
        f"https://{domain}/.well-known/jwks.json",
        cache_keys=True,
        timeout=timeout_seconds,
    )


def resolve_ai_permission(
    settings: AppSettings,
    authorization: Annotated[str | None, Header()] = None,
) -> bool:
    """The sole enforcement point for constitution.md Principle VII: AI-cost gating
    fails open, never fails closed on error. This function MUST NEVER raise —
    returns True only for a fully verified Auth0 access token whose `permissions`
    claim contains `settings.auth0_required_permission`. Every other case (no
    header, malformed/tampered/expired token, wrong audience/issuer, JWKS
    unreachable or slow, permission claim absent, or Auth0 not configured at all)
    resolves to False — the offline fallback, never an error and never granted
    access. See specs/003-auth0-access-tier/research.md item 5.
    """
    if not settings.has_auth0:
        return False
    if not authorization or not authorization.startswith("Bearer "):
        return False
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        return False

    try:
        jwks_client = _jwks_client(settings.auth0_domain, settings.auth0_jwks_timeout_seconds)
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=f"https://{settings.auth0_domain}/",
        )
    except Exception:  # noqa: BLE001 - fail open on every verification failure mode
        logger.info("AI-access token verification failed; using the offline fallback.")
        return False

    permissions = payload.get("permissions", [])
    return settings.auth0_required_permission in permissions


AiPermission = Annotated[bool, Depends(resolve_ai_permission)]
