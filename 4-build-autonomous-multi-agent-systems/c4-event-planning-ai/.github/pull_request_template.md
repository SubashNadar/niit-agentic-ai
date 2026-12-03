## What changed

<!-- One paragraph. Link the issue or plan item (docs/PLAN.md). -->

## Why

## How to test

<!-- Commands and the steps a reviewer should follow in the browser. -->

## Checklist

- [ ] `ruff check src tests migrations` passes
- [ ] `pytest -q` passes
- [ ] `npm run typecheck && npm test && npm run build` passes in `web/` (if the frontend changed)
- [ ] New or changed database columns have an Alembic migration in `migrations/versions/`
- [ ] New environment variables are documented in `.env.example` and `docs/DEPLOY.md`
- [ ] Billing, auth, or credit logic has a test that would fail without this change
- [ ] UI changes include a screenshot or short recording, checked at 360px and desktop widths
- [ ] Nothing secret is committed (`.env`, API keys, Stripe keys)
