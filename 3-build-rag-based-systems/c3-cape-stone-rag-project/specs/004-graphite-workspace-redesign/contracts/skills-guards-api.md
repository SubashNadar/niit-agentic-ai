# API Contract: Skills & Guards CRUD

Two new, structurally identical resource families. Both require `CurrentUser`
(`Authorization: Bearer <auth0-access-token>`) — **unlike every other endpoint in this
app, a missing/invalid token here is a real `401`, not a fallback path**. See
`research.md` #1 and `plan.md`'s Constitution Check for why.

## `GET /api/v1/skills`

Returns the requesting user's Skills only.

```json
{
  "items": [
    {"skill_id": "...", "name": "Bullet-point summaries", "instructions": "...",
     "enabled": true, "created_at": "...", "updated_at": null}
  ]
}
```

## `POST /api/v1/skills`

Request: `{"name": "...", "instructions": "...", "enabled": true}`
Response: `201` + the created Skill (same shape as above). `422` on validation failure
(name/instructions length — see `data-model.md`).

## `PATCH /api/v1/skills/{skill_id}`

Partial update (`name`/`instructions`/`enabled`, any subset). `404` if the id doesn't
exist **or exists but belongs to another user** — never a `403` that would leak
existence, matching the existing session-isolation convention in `app/routers/uploads.py`.

## `DELETE /api/v1/skills/{skill_id}`

`204` on success, `404` under the same not-found-or-not-yours rule above.

## `GET/POST/PATCH/DELETE /api/v1/guards`, `/api/v1/guards/{guard_id}`

Identical shapes, with fields `{"name", "rule", "behavior": "refuse"|"warn", "enabled"}`
in place of Skill's `{"name", "instructions"}`.

## Unauthenticated / Auth0-not-configured behavior

When `settings.has_auth0` is `False`, or a request omits/fails the token check, every
endpoint above returns `401` with a body identifying the requirement:
`{"detail": "Sign in required to manage Skills."}` (Guards: "...manage Guards."). This is
intentional and visible — the frontend uses it to show a real "sign in required" empty
state on the Skills/Guards/Usage pages rather than silently rendering an empty list a
user might mistake for "you have none yet."
