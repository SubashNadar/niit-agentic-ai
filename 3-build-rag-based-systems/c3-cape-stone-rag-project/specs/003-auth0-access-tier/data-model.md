# Data Model: Auth0-Gated AI Access Tier

No new database tables or columns — this feature is entirely request-scoped
verification plus one additive response field. No Alembic migration needed.

## New settings (`app/config.py`)

| Field | Type | Notes |
|---|---|---|
| auth0_domain | str \| None | e.g. `your-tenant.us.auth0.com`. `None` = feature dormant (research.md item 5) — mirrors `azure_openai_endpoint`'s optionality. |
| auth0_audience | str \| None | The Auth0 API identifier this backend validates tokens against. |
| auth0_required_permission | str | Default `"access:llm"` (research.md item 4). Overridable, not hardcoded. |
| auth0_jwks_timeout_seconds | float | Default `3.0` — bounds the JWKS fetch so an Auth0 outage can't stall a request (Principle VII). |

All four follow the existing "unset/misconfigured = safely dormant, never crash" pattern
already established for the Azure OpenAI settings.

## New dependency (`app/dependencies.py`)

```python
def resolve_ai_permission(
    authorization: Annotated[str | None, Header()] = None,
    settings: AppSettings = ...,
) -> bool:
    """Never raises. Returns True only for a fully verified Auth0 access token whose
    `permissions` claim contains settings.auth0_required_permission. Every other case
    — no header, malformed token, signature/issuer/audience/expiry failure, JWKS
    unreachable/timeout, permission absent, Auth0 not configured — returns False.
    """

AiPermission = Annotated[bool, Depends(resolve_ai_permission)]
```

Used as a third dependency on both query routes, alongside the existing `DbSession`/
`AppSettings`.

## Changed: `QueryResponse` (`app/schemas/query.py`)

One additive field, per the Principle III amendment (constitution v1.2.0):

```python
class AnswerMode(StrEnum):
    full_ai = "full_ai"
    fallback = "fallback"

class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation] = []
    confidence: float
    route_used: RouteUsed
    sources: list[SourceOut] = []
    answer_mode: AnswerMode          # NEW
```

Derivation (`research.md` item 6): `answer_mode = AnswerMode.full_ai if
effective_settings.has_azure_openai else AnswerMode.fallback` — computed once per request
from the same settings object that actually gated the generation call, not directly from
`ai_permission`, so it's always truthful even when Azure OpenAI is globally unconfigured
for an otherwise-permitted user.

## Changed: SSE contract (`app/services/streaming/events.py`)

`DoneEvent` gains the same field:

```python
class DoneEvent(BaseModel):
    final_confidence: float
    answer_mode: AnswerMode          # NEW
```

`tests/backend/test_sse_events_contract.py` is updated to assert its presence — this is
the "coordinated update" Principle III's amendment note requires, not a silent drift.

## Request changes: query routes

`POST /api/v1/query` and `POST /api/v1/query/stream` both gain the dependency above and
compute `effective_settings` (`research.md` item 1) once, threading it through
`route_query`, `embed_text`, and `generate_tokens` in place of the raw `settings`
dependency at those three call sites only — every other use of `settings` in these routes
(`relevance_floor_score`, DB access, etc.) is untouched. No change to `QueryRequest`
(the request body) — permission comes from the `Authorization` header, not the JSON body.

## No change: papers/uploads routes

Read-only paper browsing and the upload feature (`specs/002-user-paper-upload`) are
unaffected — per spec Assumptions, this feature gates only the chatbot's AI-generation
cost path.
