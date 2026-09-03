# Quickstart: Auth0-Gated AI Access Tier

Assumes the base MVP is already runnable (`specs/001-researchhub-mvp/quickstart.md`).
This covers validating the gating behavior specifically. Requires a real Auth0 tenant to
exercise the "permitted" path; the "unpermitted"/fail-open paths need no Auth0 access at
all (that's the point).

## 1. One-time Auth0 setup (outside this repo, in the Auth0 dashboard)

1. Create an API in Auth0 (this backend's `AUTH0_AUDIENCE`), with RBAC enabled and
   "Add Permissions in the Access Token" turned on.
2. Add a permission on that API, e.g. `access:llm`.
3. Create (or use) a user, assign them a role that includes `access:llm`.
4. Create an Auth0 Application (SPA type) for the frontend to use for login.

## 2. Configure environment

```bash
cd src/backend
# .env additions:
#   AUTH0_DOMAIN=your-tenant.us.auth0.com
#   AUTH0_AUDIENCE=<the API identifier from step 1>
#   AUTH0_REQUIRED_PERMISSION=access:llm     # optional, this is the default
uv sync   # picks up pyjwt[crypto]
```

```bash
cd src/frontend
# .env.local additions:
#   NEXT_PUBLIC_AUTH0_DOMAIN=your-tenant.us.auth0.com
#   NEXT_PUBLIC_AUTH0_CLIENT_ID=<the SPA application's client id>
#   NEXT_PUBLIC_AUTH0_AUDIENCE=<same API identifier as above>
npm install   # picks up @auth0/auth0-react
```

## 3. Run the app

```bash
cd src/backend && uv run uvicorn app.main:app --reload --port 8000
cd src/frontend && npm run dev
```

## 4. Verify the unpermitted path needs nothing (the safety-critical case)

```bash
curl -s -X POST localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query":"compare attention efficiency approaches"}'
# no Authorization header at all -> "answer_mode": "fallback", full valid response, no error
```

```bash
curl -s -X POST localhost:8000/api/v1/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer not-a-real-token" \
  -d '{"query":"compare attention efficiency approaches"}'
# malformed token -> still "answer_mode": "fallback", still a full valid response, no 401
```

## 5. Verify the permitted path

In the browser at `localhost:3000`, log in (Auth0 login flow) as the user configured in
step 1.3, then ask a question. Confirm the network request to `/api/v1/query` (or
`/query/stream`) carries an `Authorization: Bearer ...` header, and the response's
`answer_mode` is `"full_ai"` (assuming `AZURE_OPENAI_API_KEY`/`AZURE_OPENAI_ENDPOINT` are
also configured — otherwise it correctly still reports `"fallback"`, per
`research.md` item 6).

## 6. Verify Auth0-unreachable fails open (Principle VII, SC-005)

```bash
# temporarily point AUTH0_DOMAIN at an unreachable host, or block it at the network level
curl -s -X POST localhost:8000/api/v1/query \
  -H "Content-Type: application/json" -H "Authorization: Bearer <any-token>" \
  -d '{"query":"compare attention efficiency approaches"}'
# must complete within a few seconds with "answer_mode": "fallback" -- never hang, never 5xx
```

## Tests

```bash
uv run pytest    # DB-free unit tests: resolve_ai_permission against forged/expired/
                  # malformed tokens, missing config, and a mocked-unreachable JWKS
                  # endpoint -- none of these may raise or hang
```
The `resolve_ai_permission` unit tests are the load-bearing ones for this feature — they
directly test Constitution Principle VII (fails open in both directions: never blocks,
never wrongly grants).
