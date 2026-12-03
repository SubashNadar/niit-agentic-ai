# Architecture

Planpulse turns a conversation into an event plan. A customer answers a short intake chat, the Event Manager agent graph drafts the plan with five specialist agents, the manager reviews and revises it, and the result is stored. This document covers the system context, the containers, the agent graph, the request flows, the data model, and the trade-offs.

## 1. System context

```mermaid
flowchart LR
    customer([👤 Customer<br/>browser])
    operator([🛠️ Operator<br/>deploys and monitors])

    subgraph planpulse[Planpulse]
        app[⚙️ Planpulse API and web app]
    end

    stripe[💳 Stripe<br/>Checkout and webhooks]
    llm[🧠 LLM provider<br/>Anthropic or OpenAI<br/>optional]
    db[(💾 PostgreSQL<br/>SQLite in development)]

    customer -->|Chat, plans, credit packs<br/>HTTPS, SSE| app
    operator -->|Deploys, migrations<br/>Docker and Alembic| app
    app -->|Creates Checkout sessions<br/>HTTPS| stripe
    stripe -->|Payment webhooks<br/>signed| app
    app -->|Structured output, optional<br/>HTTPS| llm
    app -->|Users, plans, purchases, chats<br/>SQL| db
```

The LLM is optional. Without an API key every agent runs on deterministic heuristics, so the product works offline and in tests.

## 2. Containers

```mermaid
flowchart TB
    subgraph browser[Browser]
        spa[🌐 React SPA<br/>Vite, React 19, TypeScript<br/>served by nginx]
    end

    subgraph backend[Backend]
        api[🚪 FastAPI app<br/>auth, plans, chat, billing]
        intake[💬 Intake state machine<br/>intake.py, intake_llm.py]
        graph[🧭 Event Manager graph<br/>LangGraph, graph.py and manager.py]
        service[🧩 PlanningService<br/>credits, ownership, persistence]
    end

    subgraph data[Data]
        pg[(💾 PostgreSQL 16)]
        sqlite[(💾 SQLite file<br/>local only)]
    end

    spa -->|JSON over HTTPS<br/>Bearer JWT| api
    spa -->|text/event-stream<br/>chat turns| api
    api --> intake
    api --> service
    service --> graph
    service --> pg
    service --> sqlite
    api -->|webhook| stripe[💳 Stripe]
```

| Container | Path | Responsibility |
|---|---|---|
| Web app | `web/` | Single-page app. Landing, intake chat, results, pricing, and auth. Design tokens in `web/src/styles.css` and `web/src/kinetic.css` |
| API | `src/event_planner/api.py` | FastAPI routes. The route list is in the module docstring. Built with `get_app --factory` |
| Intake | `intake.py`, `intake_llm.py` | Slot-filling conversation: asks one question at a time and validates each answer |
| Planner | `graph.py`, `manager.py`, `agents.py`, `heuristics.py` | Agent graph that produces a `Blueprint` |
| Service | `service.py` | Accounts, credit reservation with refund, plan ownership, idempotent credit grants |
| Persistence | `db.py`, `migrations/` | SQLAlchemy models and Alembic migrations |
| Billing | `billing.py` | Credit packs, Stripe Checkout sessions, webhook signature verification |
| Auth | `security.py` | Argon2 password hashes, HS256 JWT access tokens |
| CLI | `cli.py` | `python -m event_planner.cli ...` prints a Markdown or JSON blueprint without the database |

## 3. Components

| Component | Module | Responsibility |
|---|---|---|
| Event Manager | `manager.py` | Plans the run, delegates via `Send`, reconciles reports, reflects, revises, synthesizes |
| Specialists | `agents.py`, `heuristics.py` | Logistics, Budget, Marketing, Schedule, and Risk agents. Each returns an `AgentReport` |
| Graph | `graph.py` | Wires nodes and edges. `EventPlanner.plan(brief)` runs it and returns a blueprint. The graph is stateless |
| State | `state.py` | `PlanState` with reducers. Reports merge by role |
| LLM factory | `llm.py` | `get_llm()` returns a chat model when a provider key is set, otherwise `None` |
| Models | `models.py` | Pydantic schemas: `EventBrief`, `AgentReport`, `Reflection`, `Blueprint` |
| Money | `money.py` | INR formatting with Indian digit grouping |
| Streaming | `streaming.py` | Server-sent event frames for the chat |

## 4. Event Manager graph

```mermaid
stateDiagram-v2
    [*] --> plan
    plan --> specialist: fan-out (Send x5)
    specialist --> reconcile: all reports merged
    reconcile --> reflect
    reflect --> synthesize: approved
    reflect --> synthesize: rejected and iteration >= MAX_REFLECTIONS
    reflect --> revise: rejected and iteration < MAX_REFLECTIONS
    revise --> specialist: fan-out with feedback and tighter ceiling
    synthesize --> [*]
```

### Delegation logic

1. **Plan.** The manager validates the brief and sets a cost ceiling at 95% of the budget. The 5% headroom absorbs estimate error.
2. **Delegate.** `fan_out` emits one `Send` per role. Each specialist receives the brief, the ceiling, and feedback from the last review. The five specialists run in parallel.
3. **Specialist work.** Each specialist gets a fixed share of the ceiling (`SHARES` in `heuristics.py`): logistics 40%, marketing 15%, schedule 8%, risk 10%, budget 2%. The remaining 25% is an unallocated reserve. With an LLM configured, the same share is a hard limit in the prompt.
4. **Reconcile (deterministic).** The manager checks four things:
   - all five roles reported,
   - total estimated spend is within the budget,
   - each role is within its allowance,
   - the schedule produced an agenda, which the preparation timeline depends on.

   Each conflict becomes a `Resolve: ...` feedback line for the next round.
5. **Reflect.** Deterministic conflicts always apply. With an LLM configured, a reviewer model can add issues. The draft is approved only when neither source reports an issue.
6. **Revise or synthesize.** A rejected draft with `iteration < MAX_REFLECTIONS` tightens the ceiling by 10%, passes the issues as feedback, and fans out again. Otherwise the manager synthesizes the blueprint with status `ready`, `ready_with_warnings`, or `needs_revision`.

## 5. Request flows

### 5.1 Intake chat turn

The chat streams each turn as server-sent events. The intake state machine decides the next question, so the model is never asked to run the conversation.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant W as Web app
    participant A as FastAPI
    participant I as Intake state machine
    participant L as LLM (optional)
    participant D as Database

    C->>W: Types an answer or taps an option
    W->>A: POST /chat/conversations/{id}/messages
    A->>D: Load conversation state
    alt LLM configured
        A->>L: Structured extraction of slot values
        L-->>A: Extraction (validated)
    else No LLM
        A->>I: extract_offline(text) on the first message only
    end
    A->>I: absorb(values) fills empty slots only
    I-->>A: Reply and next action (continue, ready, confirm)
    A-->>W: event: token ... event: state (collected, missing, options)
    A->>D: Save conversation
    A-->>W: event: done
    opt Customer confirms
        W->>A: Confirm message
        A->>A: create_plan (see 5.2)
        A-->>W: event: plan_created, then done
    end
```

### 5.2 Plan creation

Credits are reserved before planning, so two requests cannot both spend the last credit. A failed run refunds the credit.

```mermaid
sequenceDiagram
    autonumber
    participant A as FastAPI
    participant S as PlanningService
    participant D as Database
    participant G as Event Manager graph

    A->>S: create_plan(user, brief)
    S->>D: UPDATE users SET credits = credits - 1 WHERE credits >= 1
    alt No credit reserved
        D-->>S: 0 rows
        S-->>A: 402 out of credits
    else Credit reserved
        D-->>S: 1 row
        S->>G: plan(brief)
        alt Planning raises
            G-->>S: error
            S->>D: refund credit
            S-->>A: error
        else Planning succeeds
            G-->>S: Blueprint
            S->>D: INSERT plans (brief, blueprint, status)
            S-->>A: plan
        end
    end
```

Adjusting a plan follows the same reserve, plan, and refund path. The stored brief is merged with the new values, the graph runs again, and the row is updated.

### 5.3 Credit purchase

The browser redirect never grants credits. Only the signed webhook does.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant W as Web app
    participant A as FastAPI
    participant St as Stripe
    participant D as Database

    C->>W: Choose a credit pack
    W->>A: POST /billing/checkout
    A->>St: Create Checkout session (INR, metadata: user, credits)
    St-->>A: Session URL
    A-->>W: Redirect URL
    C->>St: Pays
    St->>A: POST /billing/webhook (signed)
    A->>A: Verify signature, check payment_status = paid
    A->>D: INSERT purchases (stripe_session_id as key), add credits
    alt Session already recorded
        D-->>A: Conflict, nothing granted
    end
    St-->>W: Redirect to /billing/success (balance refresh only)
```

## 6. Data model

```mermaid
erDiagram
    USERS ||--o{ PLANS : owns
    USERS ||--o{ PURCHASES : makes
    USERS ||--o{ INTAKE_CONVERSATIONS : has
    PLANS o|--o| INTAKE_CONVERSATIONS : "created from"

    USERS {
        int id PK
        string email UK
        string password_hash
        int credits
        datetime created_at
    }
    PLANS {
        string id PK
        int owner_id FK
        json brief
        json blueprint
        string status
        datetime created_at
        datetime updated_at
    }
    PURCHASES {
        string stripe_session_id PK
        int user_id FK
        int credits
        int amount_cents
        datetime created_at
    }
    INTAKE_CONVERSATIONS {
        string id PK
        int owner_id FK
        json state
        json messages
        string status
        string plan_id FK
        datetime created_at
        datetime updated_at
    }
```

The `purchases` primary key is the Stripe session ID, so a replayed webhook inserts nothing and grants nothing. Migrations live in `migrations/versions/`: `3058b08529ba` creates the first three tables and `4e6b4118fae8` adds `intake_conversations`.

## 7. Credits and billing

- A new account starts with one credit.
- `POST /billing/checkout` creates a Stripe Checkout session in INR. Amounts are in paise (`unit_amount`). The user ID and credit count go in the session metadata.
- `POST /billing/webhook` verifies the signature with `stripe.Webhook.construct_event`. Only `checkout.session.completed` with `payment_status == paid` grants credits.
- `GET /plans/{id}` checks ownership. A plan that belongs to someone else returns 404, the same as a missing plan, so IDs cannot be probed.

## 8. Model configuration

| Setting | Effect |
|---|---|
| `MODEL_NAME` | `provider:model` string passed to `init_chat_model`. Default `anthropic:claude-sonnet-5-5` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | If the matching key is missing, `get_llm()` returns `None` and every agent uses heuristics |
| `MAX_REFLECTIONS` | Maximum number of revision rounds. Default 2 |
| `DATABASE_URL` | SQLAlchemy URL. Development default is a local SQLite file |
| `JWT_SECRET`, `JWT_TTL_MINUTES` | Token signing key and lifetime. Production refuses the development default |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` | Both must be set to enable checkout and webhooks |
| `ENVIRONMENT` | `production` enables the startup checks in `Settings.validate_for_production` |

If an LLM call raises, the specialist logs the exception and uses its heuristic report, so one provider failure does not stop a run.

## 9. Trade-offs

- **Deterministic reconciliation over LLM judgement.** Budget arithmetic and missing-role checks are exact in code. The LLM reviewer is optional and only adds issues. The loop stays auditable and cheap, but softer problems go unnoticed unless a model is configured.
- **Fixed budget shares.** Shares make the offline planner predictable and testable. They are blunt: the LLM path can deviate, and reconciliation flags any role that goes over its allowance.
- **Heuristics produce no conflicts on a first pass.** Offline, specialists always fit their allowance, so the revise loop runs only when an LLM produces an over-budget or incomplete report. `test_reflection_loop_revises_then_gives_up` covers it with an over-spending model.
- **`Send` fan-out instead of a sequential chain.** Specialists are independent, so parallel fan-out cuts wall-clock time. Their outputs merge through a reducer, which is why `reports` is keyed by role.
- **Stateless graph, stored plans.** The LangGraph checkpointer was removed. Plans live in the database, so any API instance can serve any request. A half-finished run cannot resume, which is acceptable because one plan is one graph run.
- **Credit reservation before planning.** Reserving first stops two concurrent requests from spending the last credit. The cost is a refund path that must be correct, and it is tested.
- **Synchronous planning in the request.** Simple to reason about, but a slow model call holds an HTTP connection. Moving planning to a background job is the first scaling step (see `docs/PLAN.md`).
- **Intake as a state machine, not a free-form model chat.** Every question is asked in a fixed order and every answer is validated, so a missing budget cannot slip through. The trade-off is less conversational range, which the optional LLM extraction partly recovers.

## 10. Running

See [CONTRIBUTING.md](../CONTRIBUTING.md) for local setup and [DEPLOY.md](DEPLOY.md) for production. Quick check:

```bash
pip install -e ".[dev]"
pytest -q                                   # backend tests, offline
python -m event_planner.cli --event-type workshop --objective "Intro to agents" \
    --attendees 200 --budget 50000 --duration 6 --city Bengaluru
uvicorn event_planner.api:get_app --factory --reload   # http://127.0.0.1:8000/docs
```
