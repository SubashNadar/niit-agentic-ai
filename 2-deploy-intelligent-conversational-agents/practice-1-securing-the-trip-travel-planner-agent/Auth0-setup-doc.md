# Auth0 Setup Guide — Trip & Travel Planner Agent

Reference documentation for securing the React + Vite frontend and FastAPI backend with Auth0 JWT Bearer authentication and role-based access control.

---

## Architecture Overview

```
┌─────────────┐     loginWithRedirect()      ┌──────────────┐
│  React SPA  │ ───────────────────────────► │    Auth0     │
│ (travel-    │ ◄─────────────────────────── │   Tenant     │
│  guide)     │   access_token + id_token    └──────────────┘
└──────┬──────┘
       │  POST /chat
       │  Authorization: Bearer <access_token>
       ▼
┌─────────────┐
│   FastAPI   │  validate JWT (signature, iss, aud, exp)
│  /chat      │  require 'user' role → 403 if missing
└─────────────┘
```

| Component | Purpose |
|-----------|---------|
| **SPA Application** | User login in the browser (Authorization Code + PKCE) |
| **Custom API** | Defines the audience (`aud`) for access tokens |
| **Roles** | `admin` and `user` — control UI and API access |
| **Login Action** | Injects roles into ID and access tokens |
| **FastAPI** | Validates JWT and enforces authorization |

---

## Auth0 Dashboard Setup

### 1. Create the API (Resource Server)

**Applications → APIs → Create API**

| Setting | Value |
|---------|-------|
| Name | `Travel Planner API` (or any name) |
| Identifier (Audience) | `https://travel-planner-api.com` |
| Signing Algorithm | `RS256` |

> The **Identifier** must match exactly across frontend, backend, and Auth0. No trailing slash.

Optional (for permission-based access later):

- Enable **RBAC**
- Enable **Add Permissions in Access Token**

This project uses **roles**, not API permissions, for access control.

---

### 2. Create the SPA Application

**Applications → Applications → Create Application**

| Setting | Value |
|---------|-------|
| Name | `travel-guide` |
| Type | **Single Page Application** |

**Settings tab:**

| Field | Local dev value |
|-------|-----------------|
| Allowed Callback URLs | `http://localhost:5173` |
| Allowed Logout URLs | `http://localhost:5173` |
| Allowed Web Origins | `http://localhost:5173` |

Copy the **Client ID** into `frontend/.env` as `VITE_AUTH0_CLIENT_ID`.

> Never use `client_secret` in the React app. SPAs are public clients.

---

### 3. Authorize the SPA for the API (Critical)

This step prevents the error:

```
Client "<CLIENT_ID>" is not authorized to access resource server "https://travel-planner-api.com"
```

**Option A — from the API:**

1. **Applications → APIs → `https://travel-planner-api.com`**
2. Open the **Applications** tab
3. Toggle **ON** for `travel-guide`
4. Save

**Option B — from the SPA:**

1. **Applications → Applications → `travel-guide`**
2. Open the **APIs** tab
3. Authorize `https://travel-planner-api.com`
4. Save

---

### 4. Create Roles

**User Management → Roles → Create Role**

| Role | Purpose |
|------|---------|
| `admin` | Sees admin welcome message in the UI |
| `user` | Can access the chat UI and `/chat` API |

---

### 5. Assign Roles to Users

**User Management → Users → [select user] → Roles → Assign Roles**

| User type | Role to assign |
|-----------|----------------|
| Chat user | `user` |
| Admin user | `admin` |
| Blocked user | *(no role)* |

> Assigning API **permissions** alone does not block login or chat access. This app checks **roles** in code.

---

### 6. Create the Login Action (`add-roles-to-tokens`)

**Actions → Library → Build Custom → Login / Post Login**

```javascript
exports.onExecutePostLogin = async (event, api) => {
  const namespace = 'https://stateful-agent.com/roles';

  if (event.authorization) {
    api.idToken.setCustomClaim(namespace, event.authorization.roles);
    api.accessToken.setCustomClaim(namespace, event.authorization.roles);
  }
};
```

1. **Deploy** the action
2. **Actions → Flows → Login** → drag the action into the flow
3. **Apply** changes

| Token | Used by |
|-------|---------|
| ID token | React frontend (`user` object in `useAuth0()`) |
| Access token | FastAPI backend (`Authorization: Bearer ...`) |

Both must receive the roles claim.

---

## Application Types — Do Not Mix Them Up

| Application | Grant type | Used for |
|-------------|------------|----------|
| **SPA** (`travel-guide`) | Authorization Code + PKCE | Browser login via `@auth0/auth0-react` |
| **Machine-to-Machine** | `client_credentials` | Server-to-server scripts only |
| **Management API M2M** | `client_credentials` | Auth0 admin automation (`audience: .../api/v2/`) |

The React app must **only** use the SPA client. M2M `curl` examples do not apply to browser login.

---

## Environment Variables

### Frontend (`frontend/.env`)

```env
VITE_AUTH0_DOMAIN=sv-agentic-ai.us.auth0.com
VITE_AUTH0_CLIENT_ID=<your-spa-client-id>
VITE_AUTH0_AUDIENCE=https://travel-planner-api.com
VITE_AUTH0_ROLE_NAMESPACE=https://stateful-agent.com/roles
```

Restart the Vite dev server after changing `.env`.

### Backend (`backend/.env`)

```env
AUTH0_DOMAIN=sv-agentic-ai.us.auth0.com
API_AUDIENCE=https://travel-planner-api.com
AUTH0_ROLE_NAMESPACE=https://stateful-agent.com/roles
```

| Variable | Must match |
|----------|------------|
| `VITE_AUTH0_AUDIENCE` / `API_AUDIENCE` | Auth0 API Identifier exactly |
| `VITE_AUTH0_ROLE_NAMESPACE` / `AUTH0_ROLE_NAMESPACE` | Action namespace claim |
| `AUTH0_DOMAIN` | Auth0 tenant domain |

---

## Frontend Integration

### Dependencies

```bash
npm install @auth0/auth0-react
```

### Auth0Provider (`frontend/src/main.tsx`)

```tsx
<Auth0Provider
  domain={import.meta.env.VITE_AUTH0_DOMAIN}
  clientId={import.meta.env.VITE_AUTH0_CLIENT_ID}
  authorizationParams={{
    redirect_uri: window.location.origin,
    audience: import.meta.env.VITE_AUTH0_AUDIENCE,
  }}
>
  <App />
</Auth0Provider>
```

### Role-based UI (`frontend/src/App.tsx`)

| Condition | UI |
|-----------|-----|
| Not authenticated | "Please log in" |
| Has `admin` role | Admin welcome message |
| Has `user` role (not admin) | Chat component |
| Authenticated, no role | Access denied message |

### Access token for API calls (`frontend/src/ChatComponent.tsx`)

Use `useAuth0()` directly (do not narrow the prop type to `() => Promise<string>`):

```tsx
const { getAccessTokenSilently } = useAuth0();

const token = await getAccessTokenSilently({
  authorizationParams: {
    audience: import.meta.env.VITE_AUTH0_AUDIENCE,
  },
});
```

Send the token on every backend request:

```tsx
headers['Authorization'] = `Bearer ${token}`;
```

---

## Backend Integration

### Dependencies

```
python-jose[cryptography]
python-dotenv
requests
```

### JWT validation (`backend/security/security.py`)

Validation steps:

1. Extract Bearer token from `Authorization` header
2. Read `kid` from JWT header
3. Fetch JWKS from `https://{AUTH0_DOMAIN}/.well-known/jwks.json`
4. Build signing key with `jwk.construct(key)` (**not** `jwt.get_key_from_jwk` — that is PyJWT-only)
5. Decode and verify:
   - Algorithm: `RS256`
   - Audience: `API_AUDIENCE`
   - Issuer: `https://{AUTH0_DOMAIN}/`
   - Expiration: not expired

### Authorization on `/chat`

Authentication (valid JWT) is not enough. The endpoint uses `require_user_role`:

```python
@app.post("/chat")
async def chat(..., user_info: dict = Depends(require_user_role)):
    ...
```

| Result | HTTP status |
|--------|-------------|
| No token / invalid token | `401 Unauthorized` |
| Valid token, no `user` role | `403 Forbidden` |
| Valid token with `user` role | `200 OK` |

---

## Authentication vs Authorization

| Term | Question | Blocks login? |
|------|----------|---------------|
| **Authentication** | Who are you? | — |
| **Authorization** | What can you do? | **No** — enforced in app code |

All valid Auth0 users can **log in**. Users without the `user` or `admin` role:

- Can authenticate (login succeeds)
- See "Access denied" in the UI
- Receive `403` from `/chat`

---

## Expected JWT Claims

Decode the access token at [jwt.io](https://jwt.io) to verify.

### Access token (sent to FastAPI)

```json
{
  "iss": "https://sv-agentic-ai.us.auth0.com/",
  "sub": "auth0|<user-id>",
  "aud": ["https://travel-planner-api.com", "https://sv-agentic-ai.us.auth0.com/userinfo"],
  "azp": "<spa-client-id>",
  "exp": 1234567890,
  "https://stateful-agent.com/roles": ["user"]
}
```

### ID token (used by React `user` object)

Must also contain:

```json
"https://stateful-agent.com/roles": ["user"]
```

If roles appear in the access token but not the ID token, the backend works but the frontend UI will not show the correct role-based view. Fix the Login Action to set both claims.

---

## Verification Checklist

### Auth0 Dashboard

- [ ] API exists with identifier `https://travel-planner-api.com`
- [ ] SPA type is **Single Page Application**
- [ ] SPA is **authorized** on the API (Applications tab)
- [ ] Callback, Logout, and Web Origins include `http://localhost:5173`
- [ ] Roles `admin` and `user` exist
- [ ] Users have correct roles assigned
- [ ] `add-roles-to-tokens` action is deployed and in the Login flow

### Frontend

- [ ] `VITE_AUTH0_*` values match Auth0 Dashboard
- [ ] `Auth0Provider` includes `audience` in `authorizationParams`
- [ ] Chat requests include `Authorization: Bearer <token>`

### Backend

- [ ] `API_AUDIENCE` matches Auth0 API identifier
- [ ] `AUTH0_DOMAIN` matches tenant
- [ ] `/chat` returns `401` without a token
- [ ] `/chat` returns `403` for authenticated user without `user` role
- [ ] `/chat` returns `200` for user with `user` role

### Network (browser DevTools)

| Request | Expected |
|---------|----------|
| `/authorize` | `audience=https://travel-planner-api.com`, `client_id=<spa-id>` |
| Redirect after login | `?code=...&state=...` (not `?error=invalid_request`) |
| `/oauth/token` | `200` with `access_token` |

---

## Troubleshooting

### `Client is not authorized to access resource server`

**Cause:** SPA not authorized for the API in Auth0 Dashboard.

**Fix:** API → Applications tab → enable `travel-guide`.

---

### `?error=invalid_request` on redirect to localhost

**Cause:** Same as above, or audience typo.

**Fix:** Authorize SPA for API. Confirm audience is exactly `https://travel-planner-api.com`.

---

### `500` — `module 'jose.jwt' has no attribute 'get_key_from_jwk'`

**Cause:** Wrong JWK conversion API for `python-jose`.

**Fix:** Use `jwk.construct(key)` from `jose`, not `jwt.get_key_from_jwk`.

---

### User with no role can still log in and use chat

**Cause:** App only checked authentication, or frontend used `!isAdmin` to show chat (allows users with zero roles).

**Fix:** Enforce `user` role on backend (`require_user_role`) and check `isUser` explicitly in the frontend.

---

### Roles not appearing in the UI

**Cause:** Action adds roles to access token only, or wrong namespace.

**Fix:**

1. Action must call both `api.idToken.setCustomClaim` and `api.accessToken.setCustomClaim`
2. Namespace must match: `https://stateful-agent.com/roles`
3. Clear browser storage and log in again for fresh tokens

---

### `401 Invalid token: Invalid audience`

**Cause:** `API_AUDIENCE` in backend does not match token `aud` claim.

**Fix:** Align `API_AUDIENCE`, `VITE_AUTH0_AUDIENCE`, and Auth0 API Identifier exactly.

---

### Silent token refresh fails / login loop

**Cause:** Missing Allowed Web Origins.

**Fix:** Add `http://localhost:5173` to Allowed Web Origins on the SPA application.

---

## Local Development Quick Start

```bash
# Terminal 1 — backend
cd backend
.venv\Scripts\uvicorn main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

1. Open `http://localhost:5173`
2. Log in with a user that has the `user` role
3. Send a chat message
4. Confirm backend logs `200` for `POST /chat`

---

## Production Notes

When deploying, update Auth0 SPA settings with production URLs:

```
https://your-app.example.com          # Callback, Logout, Web Origins
```

Update FastAPI CORS in `backend/main.py`:

```python
allow_origins=["https://your-app.example.com"]
```

Keep `API_AUDIENCE` as the Auth0 API identifier (`https://travel-planner-api.com`) — it is not your deployed API hostname.

---

## Key Files Reference

| File | Responsibility |
|------|----------------|
| `frontend/.env` | Auth0 SPA config (Vite) |
| `frontend/src/main.tsx` | `Auth0Provider` setup |
| `frontend/src/App.tsx` | Login/logout, role-based UI |
| `frontend/src/ChatComponent.tsx` | Fetch access token, call API |
| `frontend/src/apiService.ts` | Attach Bearer token to requests |
| `backend/.env` | Auth0 validation config |
| `backend/security/security.py` | JWT validation + role enforcement |
| `backend/main.py` | Protected `/chat` endpoint |

---

*Last updated: July 2026 — Trip & Travel Planner Agent practice project*
