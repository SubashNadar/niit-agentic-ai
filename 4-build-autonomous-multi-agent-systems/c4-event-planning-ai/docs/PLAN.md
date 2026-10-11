# Delivery plan

Goal: a paid, production web app. People sign up, buy credit packs, and generate event call sheets with the planning team.

Two workstreams run in parallel. Each has one owner. The contract between them is the HTTP API.

| Workstream | Owner | Scope |
|---|---|---|
| A: Backend | `@OWNER_A` | Planning graph, API, auth, credits, Stripe, migrations, Docker, deployment |
| B: Frontend | `@OWNER_B` | React app, design system, accessibility, responsive layout, checkout UX |

## Status

| Milestone | Exit criteria | Status |
|---|---|---|
| M0 Foundations | Stateless planning graph, deterministic fallback, offline tests | Done |
| M1 Persistence and auth | Postgres models, Alembic migration, Argon2 passwords, JWT | Done |
| M2 Credits and billing | Credit reservation with refund, Stripe Checkout, idempotent webhook | Done (needs live Stripe keys to verify) |
| M3 Frontend | Landing, auth, plan list, new plan, plan view with adjust, pricing, billing return | Done (needs browser QA) |
| M4 Ops | Dockerfiles, Compose, CI, CODEOWNERS, deploy runbook | Done (images not yet built on a Docker host) |
| M5 Launch | Staging with live Stripe test mode, real LLM keys, legal pages, pricing decided, first paying customer | Not started (needs your decisions and accounts) |

## Work split

**Workstream A (backend), next up:**
1. Run `alembic upgrade head` against a real Postgres and verify the migration.
2. Verify the Stripe flow end-to-end with `stripe listen --forward-to localhost:8000/billing/webhook`.
3. Add rate limiting on `/auth/*` and `/plans` (per IP and per user).
4. Add structured logging and error reporting (Sentry or similar). Keep payment details out of logs.
5. Move the LLM call out of the request path into a background job if planning exceeds about 20 seconds.

**Workstream B (frontend), next up:**
1. Browser QA at 360px, 768px, and 1440px. Fix anything that scrolls sideways.
2. Keyboard-only pass over every flow, then a screen-reader pass on the plan view.
3. Add a password reset screen (needs an email provider from workstream A).
4. Add an account page: change email, delete account.
5. Replace the placeholder pack prices and copy with the final ones.

## Decisions needed from you

These affect what gets built. Each is a business decision, so it is not made in code.

1. **Pricing.** Starter is $29 for 5 credits and Pro is $99 for 25 credits. Both are placeholders in `src/event_planner/billing.py`.
2. **Free tier.** Each signup gets one free credit. Keep it, change it, or remove it.
3. **Refunds and terms.** A Terms of Service and a refund policy are required before taking money. Stripe Checkout can link to them.
4. **Tax.** Stripe Tax can calculate and collect sales tax or VAT. Confirm which countries you sell to.
5. **Hosting.** Pick a provider for the API container, the static web app, and Postgres. Any container host works. Set `FRONTEND_URL` and `CORS_ORIGINS` to match.
6. **LLM provider and budget.** Each plan calls the model several times. Set a monthly spend cap with the provider, and check that the credit price covers the cost per plan.
7. **Domain and email.** Needed for Stripe receipts, password reset, and the webhook URL.

## Risks

| Risk | Mitigation |
|---|---|
| A webhook is missed, so a customer pays but gets no credits | Idempotent grants keyed on the Stripe session ID. Stripe retries failed webhooks. A balance check on the success page. Manual reconciliation from the Stripe dashboard |
| LLM costs exceed the credit price | Track cost per plan in logs. Set a provider spend cap. Adjust the credit price before scaling |
| A plan runs for a long time and holds an HTTP connection | Move planning to a background job (workstream A, item 5) |
| Two people change the same file | Separate workstreams and CODEOWNERS. Small PRs. Shared contracts are reviewed by both owners |
| The database is a single SQLite file in production | `ENVIRONMENT=production` refuses to start on SQLite |
