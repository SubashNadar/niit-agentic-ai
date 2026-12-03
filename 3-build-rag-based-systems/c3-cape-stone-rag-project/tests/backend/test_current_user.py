"""DB-free, load-bearing: resolve_current_user() is the sole enforcement point for
constitution.md Principle IX (data-ownership gates fail closed, never open) -- the
deliberate inverse of resolve_ai_permission's Principle VII (fail-open). Every test here
proves the opposite guarantee from test_ai_permission_gate.py: any unverifiable
credential (missing header, malformed/expired/tampered token, wrong audience/issuer,
JWKS unreachable, Auth0 unconfigured) must raise HTTPException(401), never return a
value and never silently proceed unscoped; only a fully verified token yields the
owner id (the `sub` claim).
"""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.config import Settings
from app.dependencies import resolve_current_user, resolve_current_user_optional

TEST_DOMAIN = "test-tenant.us.auth0.com"
TEST_AUDIENCE = "https://research-hub-api"


def _rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _auth0_settings(**overrides) -> Settings:
    defaults = dict(
        auth0_domain=TEST_DOMAIN,
        auth0_audience=TEST_AUDIENCE,
        auth0_jwks_timeout_seconds=3.0,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _make_token(
    private_key,
    *,
    audience: str = TEST_AUDIENCE,
    issuer: str = f"https://{TEST_DOMAIN}/",
    subject: str | None = "auth0|test-user",
    expired: bool = False,
) -> str:
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "iat": now - 10,
        "exp": now - 1 if expired else now + 3600,
    }
    if subject is not None:
        payload["sub"] = subject
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "test-key-1"})


class _FakeSigningKey:
    def __init__(self, key):
        self.key = key


class _FakeJWKSClient:
    def __init__(self, public_key=None, raise_error: Exception | None = None):
        self._public_key = public_key
        self._raise_error = raise_error

    def get_signing_key_from_jwt(self, token: str):
        if self._raise_error is not None:
            raise self._raise_error
        return _FakeSigningKey(self._public_key)


def _patch_jwks_client(monkeypatch, fake_client) -> None:
    monkeypatch.setattr(
        "app.dependencies._jwks_client", lambda domain, timeout_seconds: fake_client
    )


# --- Happy path: valid token yields the subject claim ----------------------


def test_valid_token_returns_subject(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, subject="auth0|abc123")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    subject = resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert subject == "auth0|abc123"


# --- Every unverifiable credential -> 401, never a value, never a hang -----


def test_no_header_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=None)
    assert exc_info.value.status_code == 401


def test_malformed_token_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization="Bearer not-a-jwt")
    assert exc_info.value.status_code == 401


def test_missing_bearer_prefix_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization="just-a-token-no-prefix")
    assert exc_info.value.status_code == 401


def test_tampered_signature_raises_401(monkeypatch) -> None:
    signing_key, _unused = _rsa_keypair()
    _other_key, verifying_key = _rsa_keypair()
    token = _make_token(signing_key)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=verifying_key))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_expired_token_raises_401(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, expired=True)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_wrong_audience_raises_401(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, audience="https://someone-elses-api")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_wrong_issuer_raises_401(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, issuer="https://a-different-tenant.us.auth0.com/")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_missing_subject_claim_raises_401(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, subject=None)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_jwks_timeout_raises_401(monkeypatch) -> None:
    private_key, _public_key = _rsa_keypair()
    token = _make_token(private_key)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(raise_error=TimeoutError("jwks unreachable")))

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_jwks_connection_error_raises_401(monkeypatch) -> None:
    private_key, _public_key = _rsa_keypair()
    token = _make_token(private_key)
    _patch_jwks_client(
        monkeypatch, _FakeJWKSClient(raise_error=ConnectionError("could not reach Auth0"))
    )

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(_auth0_settings(), authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401


def test_auth0_not_configured_raises_401_without_network_call(monkeypatch) -> None:
    def _fail_if_called(domain, timeout_seconds):
        raise AssertionError("JWKS client must not be constructed when Auth0 is unconfigured")

    monkeypatch.setattr("app.dependencies._jwks_client", _fail_if_called)
    settings = _auth0_settings(auth0_domain=None, auth0_audience=None)

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(settings, authorization="Bearer irrelevant")
    assert exc_info.value.status_code == 401


def test_auth0_partially_configured_raises_401_without_network_call(monkeypatch) -> None:
    def _fail_if_called(domain, timeout_seconds):
        raise AssertionError("JWKS client must not be constructed when audience is unset")

    monkeypatch.setattr("app.dependencies._jwks_client", _fail_if_called)
    settings = _auth0_settings(auth0_audience=None)

    with pytest.raises(HTTPException) as exc_info:
        resolve_current_user(settings, authorization="Bearer irrelevant")
    assert exc_info.value.status_code == 401


# --- resolve_current_user_optional: same checks, None instead of raising -----------


def test_optional_valid_token_returns_subject(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, subject="auth0|abc123")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert (
        resolve_current_user_optional(_auth0_settings(), authorization=f"Bearer {token}")
        == "auth0|abc123"
    )


def test_optional_no_header_returns_none() -> None:
    assert resolve_current_user_optional(_auth0_settings(), authorization=None) is None


def test_optional_malformed_token_returns_none() -> None:
    assert (
        resolve_current_user_optional(_auth0_settings(), authorization="Bearer not-a-jwt") is None
    )


def test_optional_auth0_not_configured_returns_none_without_network_call(monkeypatch) -> None:
    def _fail_if_called(domain, timeout_seconds):
        raise AssertionError("JWKS client must not be constructed when Auth0 is unconfigured")

    monkeypatch.setattr("app.dependencies._jwks_client", _fail_if_called)
    settings = _auth0_settings(auth0_domain=None, auth0_audience=None)

    assert resolve_current_user_optional(settings, authorization="Bearer irrelevant") is None
