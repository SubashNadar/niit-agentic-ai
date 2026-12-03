# Deployment runbook

This runbook takes the app from a fresh checkout to a live site with payments. It assumes Docker and a Stripe account.

## 1. Required environment variables

Set these in your host's secret store. Never put them in the repo.

| Variable | Example | Notes |
|---|---|---|
| `ENVIRONMENT` | `production` | Turns on the production guards in `config.py` |
| `DATABASE_URL` | `postgresql+psycopg://user:pass@host:5432/planpulse` | Postgres only. SQLite is refused in production |
| `JWT_SECRET` | 48+ random characters | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ANTHROPIC_API_KEY` | `sk-ant-...` | Or `OPENAI_API_KEY` with a matching `MODEL_NAME` |
| `MODEL_NAME` | `anthropic:claude-sonnet-5-5` | `provider:model` string |
| `STRIPE_SECRET_KEY` | `sk_live_...` | Use `sk_test_...` on staging |
| `STRIPE_WEBHOOK_SECRET` | `whsec_...` | From the webhook endpoint in step 4 |
| `FRONTEND_URL` | `https://app.example.com` | Used in Checkout redirect URLs |
| `CORS_ORIGINS` | `https://app.example.com` | Comma-separated. Only the web origin |
| `WEB_CONCURRENCY` | `2` | Uvicorn worker count. Optional |
| `MAX_REFLECTIONS` | `2` | Optional |

The API refuses to start in production if `JWT_SECRET` is the development default or shorter than 32 characters, if the Stripe keys are missing, or if `DATABASE_URL` is SQLite.

## 2. Database

1. Create a Postgres 16 database. Enable automatic backups and point-in-time recovery.
2. Run the migrations once per release, before the new API version starts:

   ```bash
   DATABASE_URL=postgresql+psycopg://... alembic upgrade head
   ```

   The API container runs this on start, which is safe because migrations are idempotent. For larger deployments, run it as a separate deploy step instead.

3. To roll back a migration: `alembic downgrade -1`. Test this on staging first.

## 3. API container

```bash
docker build -t planpulse-api .
docker run --env-file prod.env -p 8000:8000 planpulse-api
```

Check `GET /health` returns `{"status":"ok"}`. Put the API behind HTTPS. Use the `--proxy-headers` flag, which the image already sets.

## 4. Stripe

1. In the Stripe dashboard, create a webhook endpoint at `https://api.example.com/billing/webhook`.
2. Subscribe it to **`checkout.session.completed`** only. Other events are ignored.
3. Copy the signing secret into `STRIPE_WEBHOOK_SECRET`.
4. For staging, test with the Stripe CLI:

   ```bash
   stripe listen --forward-to localhost:8000/billing/webhook
   ```

   Buy a pack with a test card (`4242 4242 4242 4242`). The balance should rise by the pack size. Repeat the same webhook event and confirm the balance does not change again.

5. Stripe retries failed webhook deliveries for up to three days. Watch the endpoint's failure rate in the dashboard.

## 5. Web container

The API URL is compiled into the bundle, so build a separate image for each environment:

```bash
docker build --build-arg VITE_API_URL=https://api.example.com -t planpulse-web ./web
docker run -p 8080:80 planpulse-web
```

Serve it over HTTPS. The nginx config already handles client-side routes and sets security headers.

## 6. Release checklist

- [ ] CI is green on `main`
- [ ] Migrations tested on a copy of production data
- [ ] `/health` returns 200 on the new API
- [ ] A test purchase on staging granted the right credits
- [ ] Error reporting is receiving events from the new release
- [ ] Rollback plan: previous image tag and `alembic downgrade` if the migration was destructive

## 7. Operating notes

- **Missed grants.** Look up the Stripe session ID in the `purchases` table. If it is missing, check the webhook delivery log in Stripe and resend it. The grant is idempotent, so resending is safe.
- **LLM outages.** Each agent falls back to heuristic plans when the model fails, so plans still complete. Expect reduced quality, not errors. Credits are refunded if planning raises an exception.
- **Costs.** Each plan makes several model calls. Watch the provider's spend dashboard and keep the credit price above the cost per plan.
