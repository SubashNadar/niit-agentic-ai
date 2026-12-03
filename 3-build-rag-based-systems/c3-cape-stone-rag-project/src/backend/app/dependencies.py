"""FastAPI dependency providers."""

import logging
from collections.abc import Generator
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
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
    returns True for any fully verified Auth0 access token (any authenticated user).
    Every other case (no header, malformed/tampered/expired token, wrong
    audience/issuer, JWKS unreachable or slow, or Auth0 not configured at all)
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
        jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=f"https://{settings.auth0_domain}/",
        )
    except Exception:  # noqa: BLE001 - fail open on every verification failure mode
        logger.info("AI-access token verification failed; using the offline fallback.")
        return False

    return True


AiPermission = Annotated[bool, Depends(resolve_ai_permission)]


def resolve_current_user(
    settings: AppSettings,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """The enforcement point for constitution.md Principle IX: data-ownership gates fail
    closed, never open — the deliberate inverse of `resolve_ai_permission` above. Used
    only by endpoints whose entire purpose is a specific user's private data (Skills,
    Guards, and their attachment) — every other endpoint in this app keeps using
    `AiPermission`'s fail-open behavior unchanged.

    Returns the verified token's `sub` claim (the owner id). Raises `HTTPException(401)`
    on every failure mode: `settings.has_auth0` is False, no/malformed `Authorization`
    header, or the token fails verification (expired/tampered/wrong audience/issuer,
    JWKS unreachable) — never returns a value in any of those cases, and never silently
    grants an unscoped/anonymous identity.
    """
    subject = resolve_current_user_optional(settings, authorization)
    if subject is None:
        raise HTTPException(status_code=401, detail="Sign in required.")
    return subject


def resolve_current_user_optional(
    settings: Settings, authorization: str | None
) -> str | None:
    """The same verification `resolve_current_user` performs, but returns `None` on
    every failure instead of raising — for callers like `POST /api/v1/query` that must
    keep working anonymously (an unresolved owner just means "no Skills/Guards apply to
    this request"), unlike Skills/Guards/Usage's own routes which require a real login.
    """
    if not settings.has_auth0:
        return None
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        return None

    try:
        jwks_client = _jwks_client(settings.auth0_domain, settings.auth0_jwks_timeout_seconds)
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=f"https://{settings.auth0_domain}/",
        )
    except Exception:  # noqa: BLE001 - any verification failure -> None, never raise
        logger.info("Optional CurrentUser token verification failed; treating as anonymous.")
        return None

    return claims.get("sub")


CurrentUser = Annotated[str, Depends(resolve_current_user)]


def _resolve_optional_current_user_id(
    settings: AppSettings,
    authorization: Annotated[str | None, Header()] = None,
) -> str | None:
    return resolve_current_user_optional(settings, authorization)


# Query routes' own owner-attribution dependency (research.md #1/#5): resolves the
# requesting user's id when a valid token is present, `None` otherwise — never raises,
# so anonymous/offline querying is unaffected. Distinct from `CurrentUser` above, which
# requires one.
OptionalCurrentUserId = Annotated[str | None, Depends(_resolve_optional_current_user_id)]
