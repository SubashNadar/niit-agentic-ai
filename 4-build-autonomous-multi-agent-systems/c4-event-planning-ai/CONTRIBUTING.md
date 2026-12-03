# Contributing

Two people work on this repo: one owns the backend (workstream A) and one owns the frontend and design (workstream B). The plan and the milestones are in [docs/PLAN.md](docs/PLAN.md). Read that first.

## Setup

Backend (Python 3.12 is required):

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env              # leave the Stripe and API keys empty for offline work
pytest -q
```

Frontend (Node 22):

```bash
cd web
npm ci
npm run dev                       # http://localhost:5173, talks to the API on :8000
```

Run the API in a separate terminal: `uvicorn event_planner.api:get_app --factory --reload`. Migrations for a local database: `alembic upgrade head`.

## Workflow

1. Branch from `main`. Use `a/<topic>` for backend work and `b/<topic>` for frontend work, for example `a/stripe-webhook-retries` or `b/plan-view-mobile`.
2. Keep one concern per PR. Small PRs get reviewed faster.
3. Open a PR. CI must pass. CODEOWNERS reviews the paths you changed.
4. Squash-merge into `main`. `main` is protected: no direct pushes.

## Contracts between the two workstreams

- The API shape is defined by `src/event_planner/api.py` and mirrored by `web/src/types.ts`. If you change one, change the other in the same PR.
- Breaking API changes need both owners to approve, and a note in the PR description.
- Schema changes need an Alembic migration (`alembic revision --autogenerate -m "<what>"`). Read the generated file before committing it.

## Rules

- Never commit `.env`, keys, or real customer data. Use `.env.example` for new variables.
- Credits and payments change only through the Stripe webhook and the service layer. Do not add code paths that grant credits from the browser.
- Each new feature needs a test that would fail without it. Billing and credit logic needs one.
- Run `ruff check` before pushing. The CI runs the same check.
