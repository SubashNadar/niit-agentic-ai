"""DB-free, load-bearing: resolve_ai_permission() is the sole enforcement point for
constitution.md Principle VII (AI-cost gating fails open, never fails closed on error).
Grants access to any authenticated (fully verified) Auth0 user -- the `permissions`
claim is no longer checked. Every test here proves one of two directions of that
guarantee: an invalid/unverifiable credential must never be treated as granted access,
and a verification failure of any kind (malformed token, expired, wrong
audience/issuer, JWKS unreachable, Auth0 unconfigured) must never raise or block —
always a plain `False`, meaning "use the offline fallback."
"""

import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app.config import Settings
from app.dependencies import resolve_ai_permission

TEST_DOMAIN = "test-tenant.us.auth0.com"
TEST_AUDIENCE = "https://research-hub-api"
TEST_PERMISSION = "access:llm"


def _rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _auth0_settings(**overrides) -> Settings:
    defaults = dict(
        auth0_domain=TEST_DOMAIN,
        auth0_audience=TEST_AUDIENCE,
        auth0_required_permission=TEST_PERMISSION,
        auth0_jwks_timeout_seconds=3.0,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _make_token(
    private_key,
    *,
    audience: str = TEST_AUDIENCE,
    issuer: str = f"https://{TEST_DOMAIN}/",
    permissions: tuple[str, ...] = (TEST_PERMISSION,),
    expired: bool = False,
) -> str:
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "sub": "auth0|test-user",
        "iat": now - 10,
        "exp": now - 1 if expired else now + 3600,
        "permissions": list(permissions),
    }
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "test-key-1"})


class _FakeSigningKey:
    def __init__(self, key):
        self.key = key


class _FakeJWKSClient:
    """Stands in for PyJWKClient so tests never hit a real network."""

    def __init__(self, public_key=None, raise_error: Exception | None = None):
        self._public_key = public_key
        self._raise_error = raise_error

    def get_signing_key_from_jwt(self, token: str):
        if self._raise_error is not None:
            raise self._raise_error
        return _FakeSigningKey(self._public_key)


def _patch_jwks_client(monkeypatch, fake_client) -> None:
    monkeypatch.setattr("app.dependencies._jwks_client", lambda domain, timeout_seconds: fake_client)


# --- T010: happy path -------------------------------------------------------


def test_valid_token_with_permission_grants_access(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is True


# --- T018: every invalid/unverifiable credential denies, never raises ------


def test_no_header_denies_without_raising() -> None:
    assert resolve_ai_permission(_auth0_settings(), authorization=None) is False


def test_malformed_token_denies_without_raising() -> None:
    # Fails before any JWKS lookup is even attempted -- not valid JWT structure.
    assert resolve_ai_permission(_auth0_settings(), authorization="Bearer not-a-jwt") is False


def test_missing_bearer_prefix_denies_without_raising() -> None:
    assert resolve_ai_permission(_auth0_settings(), authorization="just-a-token-no-prefix") is False


def test_tampered_signature_denies_without_raising(monkeypatch) -> None:
    signing_key, _unused = _rsa_keypair()
    _other_key, verifying_key = _rsa_keypair()
    # Token signed by a different private key than the one JWKS says is valid.
    token = _make_token(signing_key)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=verifying_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


def test_expired_token_denies_without_raising(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, expired=True)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


def test_wrong_audience_denies_without_raising(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, audience="https://someone-elses-api")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


def test_wrong_issuer_denies_without_raising(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, issuer="https://a-different-tenant.us.auth0.com/")
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


def test_missing_permission_claim_still_grants_access(monkeypatch) -> None:
    # Any authenticated (verified) user gets AI access now -- the `permissions`
    # claim is no longer checked, so its absence doesn't matter.
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, permissions=())
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is True


def test_unrelated_permission_still_grants_access(monkeypatch) -> None:
    private_key, public_key = _rsa_keypair()
    token = _make_token(private_key, permissions=("some:other-permission",))
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(public_key=public_key))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is True


# --- T019: JWKS unreachable / times out -> deny, never raise, never hang ---


def test_jwks_timeout_denies_without_raising(monkeypatch) -> None:
    private_key, _public_key = _rsa_keypair()
    token = _make_token(private_key)
    _patch_jwks_client(monkeypatch, _FakeJWKSClient(raise_error=TimeoutError("jwks unreachable")))

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


def test_jwks_connection_error_denies_without_raising(monkeypatch) -> None:
    private_key, _public_key = _rsa_keypair()
    token = _make_token(private_key)
    _patch_jwks_client(
        monkeypatch, _FakeJWKSClient(raise_error=ConnectionError("could not reach Auth0"))
    )

    assert resolve_ai_permission(_auth0_settings(), authorization=f"Bearer {token}") is False


# --- T020: Auth0 not configured -> deny immediately, no network call ------


def test_auth0_not_configured_denies_without_network_call(monkeypatch) -> None:
    def _fail_if_called(domain, timeout_seconds):
        raise AssertionError("JWKS client must not be constructed when Auth0 is unconfigured")

    monkeypatch.setattr("app.dependencies._jwks_client", _fail_if_called)
    settings = _auth0_settings(auth0_domain=None, auth0_audience=None)

    assert resolve_ai_permission(settings, authorization="Bearer irrelevant") is False


def test_auth0_partially_configured_denies_without_network_call(monkeypatch) -> None:
    def _fail_if_called(domain, timeout_seconds):
        raise AssertionError("JWKS client must not be constructed when audience is unset")

    monkeypatch.setattr("app.dependencies._jwks_client", _fail_if_called)
    settings = _auth0_settings(auth0_audience=None)

    assert resolve_ai_permission(settings, authorization="Bearer irrelevant") is False
