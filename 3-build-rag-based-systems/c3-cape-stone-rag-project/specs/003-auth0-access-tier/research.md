# Phase 0 Research: Auth0-Gated AI Access Tier

All unknowns below are resolved; none carry forward as `NEEDS CLARIFICATION`.

## 1. How to reuse the existing offline fallback instead of building a second one

**Decision**: Every Azure-OpenAI-gated call site (`app/services/routing/classifier.py`,
`app/services/retrieval/embeddings.py`, `app/services/generation/llm_client.py`) already
branches on a single flag: `settings.has_azure_openai`. Rather than threading a new
`ai_permission: bool` parameter through all three modules (and every function that calls
them), compute one **request-scoped, permission-aware copy** of `Settings` at the top of
each of the two query routes (`POST /api/v1/query`, `POST /api/v1/query/stream`):

```python
effective_settings = (
    settings if ai_permission
    else settings.model_copy(update={"azure_openai_api_key": None, "azure_openai_endpoint": None})
)
```

and pass `effective_settings` everywhere `settings` is currently passed to `route_query`,
`embed_text`, and `generate_tokens`. When `ai_permission` is `False`,
`effective_settings.has_azure_openai` is `False`, so every existing fallback branch fires
exactly as it already does when no API keys are configured at all — this is a literal,
word-for-word match for the spec's own framing ("the same deterministic behavior the
whole system already uses when no LLM API key is configured").

**Rationale**: Zero changes to `classifier.py`, `embeddings.py`, or `llm_client.py` — the
entire feature becomes "compute one boolean, clone one settings object, do it at exactly
two call sites." Smaller surface area to review and test than threading a new parameter
through three modules and every function signature between the route and them. `Settings`
is a Pydantic model; `model_copy(update=...)` returns a new instance — the process-wide
`@lru_cache`d singleton from `get_settings()` is never mutated (mutating it would leak the
override across concurrent requests, a serious bug this design avoids by construction).

**Alternatives considered**:
- *New `use_llm: bool` parameter on `classify`/`embed_text`/`generate_tokens`*: rejected —
  three signature changes plus updating every call site vs. one clone at the routing
  layer, for the identical runtime behavior.
- *Mutate the cached `Settings` object per-request*: rejected outright — cross-request
  data race under any concurrency (multiple in-flight requests with different
  permissions would corrupt each other's view of the keys).

## 2. Token verification library (backend)

**Decision**: `PyJWT` (`pyjwt[crypto]`), using its built-in `PyJWKClient` for cached JWKS
key fetching.

**Rationale**: PyJWT is actively maintained, has first-party JWKS client support with
built-in key caching (no separate JWKS-caching library needed), and is a small,
single-purpose dependency — not on the constitution's forbidden-dependency list (that
list names ML/eval/task-queue packages, not JWT/auth libraries), so no constitution
amendment is needed for this specific package, unlike `pymupdf`/`pdfplumber` in
`specs/002-user-paper-upload`.

**Alternatives considered**:
- *`python-jose[cryptography]`*: rejected — functionally similar but less actively
  maintained; PyJWT's built-in `PyJWKClient` already covers what `python-jose` would need
  a companion library for.
- *Auth0's own `auth0-python` SDK*: rejected for token *verification* — that SDK is
  oriented around Auth0's Management/Authentication APIs (creating users, etc.), which
  this feature explicitly keeps entirely inside the Auth0 dashboard (FR-008); verifying an
  already-issued access token is a generic JWT+JWKS operation that doesn't need it.

## 3. Frontend Auth0 integration

**Decision**: `@auth0/auth0-react` (built on `@auth0/auth0-spa-js`) — a client-side-only
SDK (`useAuth0()` hook: `loginWithRedirect`, `logout`, `getAccessTokenSilently`).

**Rationale**: CLAUDE.md documents the frontend as calling the backend directly from the
browser with no proxy route, specifically so Vercel function-duration limits don't apply
to SSE. `@auth0/nextjs-auth0` (the alternative, Next.js-integrated SDK) is built around
Next.js server-side route handlers and server-managed sessions/cookies — a real
architectural addition this app doesn't otherwise have. The client-only SPA SDK fits the
existing shape exactly: the browser gets an access token from Auth0 directly and attaches
it as `Authorization: Bearer <token>` on `fetch()` calls to the FastAPI backend, the same
pattern already established for `X-Session-Id` in `specs/002-user-paper-upload`.

**Alternatives considered**:
- *`@auth0/nextjs-auth0`*: rejected — introduces server-side session routes/cookies this
  app's architecture deliberately doesn't have elsewhere; more moving parts for no
  benefit given there's nothing server-rendered that needs the user's identity.

## 4. Permission claim design

**Decision**: One Auth0 RBAC permission string, e.g. `access:llm`, configured on the
Auth0 API and assigned to permitted users' roles (entirely inside Auth0, per FR-008).
Enabled via Auth0's "Add Permissions in the Access Token" API setting, so the verified
access token's `permissions` claim already contains it — no extra Auth0 Management API
call needed per request. Settings gain `auth0_required_permission: str = "access:llm"`
(overridable, not hardcoded).

**Rationale**: Matches the spec's Assumption ("a single specific permission is sufficient
... no multiple tiers"). Reading `permissions` directly off the verified access token
means permission-checking costs nothing beyond the JWT verification already happening —
no additional network call, no additional latency, and nothing that could itself become a
new failure mode needing its own fail-open handling.

## 5. Fail-open verification (Principle VII)

**Decision**: `resolve_ai_permission()` (new `app/dependencies.py` function) is a single
function that **never raises** — every failure mode (missing header, malformed token,
signature/issuer/audience/expiry failure, JWKS fetch timeout or network error, permission
claim absent, or any other exception) is caught and mapped to `return False`. JWKS
fetching goes through a short, explicit timeout (a few seconds) so an unreachable Auth0
cannot stall a request — satisfies FR-009/SC-005 and Constitution Principle VII directly.
When `AUTH0_DOMAIN`/`AUTH0_AUDIENCE` aren't configured at all, the function short-circuits
to `False` immediately with no network activity — mirrors the existing
`settings.has_azure_openai` "unset = safely dormant" pattern exactly.

**Rationale**: A single, narrow function with one boolean return type and no raise paths
is the simplest thing that can satisfy "must never error, must never hang, must never
incorrectly grant access" simultaneously — the three failure directions the spec and the
new constitution principle both call out. Keeping it as one function (not scattered
try/excepts across call sites) makes it directly, exhaustively testable.

**Alternatives considered**:
- *Raise `HTTPException` on verification failure, let the route decide*: rejected — this
  is exactly the "gate must never result in an error page" failure mode the spec forbids;
  putting the fail-open behavior in the dependency itself makes it impossible for a future
  route to get this wrong.

## 6. Surfacing `answer_mode` to the client

**Decision**: `answer_mode` is derived from the same `effective_settings.has_azure_openai`
used for the actual generation call — i.e., it reports what really happened this request
(including the case where a permitted user still gets `"fallback"` because Azure OpenAI
itself isn't configured at all globally), not merely whether permission was granted.
Added as one field on `QueryResponse` and mirrored on the SSE `done` event
(`data-model.md`), per the Principle III amendment.

**Rationale**: A field that only reflected "was the user permitted" could show
`"full_ai"` for a permitted user even when the system had no Azure OpenAI configured and
therefore silently served the offline stub — actively misleading. Deriving it from the
same flag that gated the real calls guarantees it's always truthful about what generated
the answer.
