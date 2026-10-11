"""FastAPI backend: accounts, credits, plans, and Stripe billing.

Route summary
    POST /auth/signup, POST /auth/login     -> access token
    GET  /me                                 -> current user and credits
    POST /plans, GET /plans, GET /plans/{id} -> plan lifecycle (costs 1 credit to create)
    POST /plans/{id}/adjust                  -> re-plan with changes (costs 1 credit)
    POST /chat/conversations                 -> start an intake chat
    GET  /chat/conversations/{id}            -> transcript and collected details
    POST /chat/conversations/{id}/messages   -> one customer message, streamed as SSE
    GET  /billing/packs                      -> purchasable credit packs
    POST /billing/checkout                   -> Stripe Checkout URL
    POST /billing/webhook                    -> Stripe webhook, grants credits
    GET  /health
"""

import logging
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError
from sqlalchemy.orm import Session, sessionmaker

from . import intake, intake_llm, streaming
from .billing import PACKS, BillingNotConfigured, create_checkout_url, verify_webhook
from .config import Settings
from .db import Base, User, make_engine, make_session_factory
from .graph import EventPlanner
from .llm import get_llm
from .models import Blueprint, EventBrief
from .security import create_access_token, decode_access_token
from .service import (
    ConversationRecord,
    EmailTaken,
    InsufficientCredits,
    InvalidCredentials,
    NotFound,
    PlanningService,
)

bearer = HTTPBearer(auto_error=False)
log = logging.getLogger(__name__)


# Request and response schemas ------------------------------------------------


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeResponse(BaseModel):
    id: int
    email: str
    credits: int


class PlanSummary(BaseModel):
    id: str
    status: str
    event_type: str
    attendees: int
    budget_inr: float
    total_cost_inr: float


class PlanResponse(BaseModel):
    plan_id: str
    blueprint: Blueprint


class AdjustRequest(BaseModel):
    """Any subset of brief fields. Only the fields you send are changed."""

    model_config = ConfigDict(extra="forbid")

    event_type: str | None = None
    objective: str | None = None
    attendees: int | None = Field(default=None, gt=0)
    budget_inr: float | None = Field(default=None, gt=0)
    duration_hours: float | None = Field(default=None, ge=2, le=240)
    date: str | None = None
    city: str | None = None
    venue_preference: str | None = None


class PackResponse(BaseModel):
    key: str
    name: str
    credits: int
    price_inr: float


class CheckoutRequest(BaseModel):
    pack: str


class CheckoutResponse(BaseModel):
    url: str


class ChatMessage(BaseModel):
    role: Literal["assistant", "user"]
    content: str


class CollectedItem(BaseModel):
    key: str
    label: str
    value: str


class ConversationOut(BaseModel):
    id: str
    status: Literal["collecting", "ready", "planned"]
    plan_id: str | None
    messages: list[ChatMessage]
    collected: list[CollectedItem]
    missing: list[str]
    ready: bool
    options: dict | None = None


class ConversationSummary(BaseModel):
    id: str
    title: str
    status: Literal["collecting", "ready", "planned"]
    plan_id: str | None
    updated_at: str | None
    progress: int = 0


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


# App factory -----------------------------------------------------------------


def create_app(settings: Settings | None = None, planner: EventPlanner | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate_for_production()

    engine = make_engine(settings.database_url)
    sessions: sessionmaker[Session] = make_session_factory(engine)
    service = PlanningService(sessions, planner or EventPlanner())

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # Dev and test convenience. In production, run `alembic upgrade head` as a deploy step.
        if not settings.is_production:
            Base.metadata.create_all(engine)
        yield

    app = FastAPI(title="Planpulse API", version="0.2.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.service = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def current_user(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
        unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        if creds is None:
            raise unauthorized
        user_id = decode_access_token(creds.credentials, settings.jwt_secret)
        user = service.get_user(user_id) if user_id is not None else None
        if user is None:
            raise unauthorized
        return user

    CurrentUser = Annotated[User, Depends(current_user)]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # Auth ---------------------------------------------------------------

    def token_for(user: User) -> TokenResponse:
        token = create_access_token(user.id, settings.jwt_secret, settings.jwt_ttl_minutes)
        return TokenResponse(access_token=token)

    @app.post("/auth/signup", response_model=TokenResponse, status_code=201)
    def signup(body: Credentials) -> TokenResponse:
        try:
            user = service.signup(body.email, body.password)
        except EmailTaken:
            raise HTTPException(status_code=409, detail="Email already registered") from None
        return token_for(user)

    @app.post("/auth/login", response_model=TokenResponse)
    def login(body: Credentials) -> TokenResponse:
        try:
            user = service.authenticate(body.email, body.password)
        except InvalidCredentials:
            raise HTTPException(status_code=401, detail="Invalid email or password") from None
        return token_for(user)

    @app.get("/me", response_model=MeResponse)
    def me(user: CurrentUser) -> MeResponse:
        return MeResponse(id=user.id, email=user.email, credits=user.credits)

    # Plans --------------------------------------------------------------

    @app.post("/plans", response_model=PlanResponse, status_code=201)
    def create_plan(brief: EventBrief, user: CurrentUser) -> PlanResponse:
        try:
            record = service.create_plan(user.id, brief)
        except InsufficientCredits:
            raise HTTPException(status_code=402, detail="No credits left. Buy a credit pack to continue.") from None
        return PlanResponse(plan_id=record.id, blueprint=record.blueprint)

    @app.get("/plans", response_model=list[PlanSummary])
    def list_plans(user: CurrentUser) -> list[PlanSummary]:
        return [
            PlanSummary(
                id=p.id,
                status=p.blueprint.status,
                event_type=p.blueprint.brief.event_type,
                attendees=p.blueprint.brief.attendees,
                budget_inr=p.blueprint.brief.budget_inr,
                total_cost_inr=p.blueprint.total_cost_inr,
            )
            for p in service.list_plans(user.id)
        ]

    @app.get("/plans/{plan_id}", response_model=PlanResponse)
    def get_plan(plan_id: str, user: CurrentUser) -> PlanResponse:
        try:
            record = service.get_plan(user.id, plan_id)
        except NotFound:
            raise HTTPException(status_code=404, detail="Plan not found") from None
        return PlanResponse(plan_id=record.id, blueprint=record.blueprint)

    @app.post("/plans/{plan_id}/adjust", response_model=PlanResponse)
    def adjust_plan(plan_id: str, changes: AdjustRequest, user: CurrentUser) -> PlanResponse:
        try:
            record = service.adjust_plan(user.id, plan_id, changes.model_dump(exclude_none=True))
        except NotFound:
            raise HTTPException(status_code=404, detail="Plan not found") from None
        except InsufficientCredits:
            raise HTTPException(status_code=402, detail="No credits left. Buy a credit pack to continue.") from None
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_url=False)) from None
        return PlanResponse(plan_id=record.id, blueprint=record.blueprint)

    # Chat intake ----------------------------------------------------------

    def conversation_out(record: ConversationRecord) -> ConversationOut:
        view = intake.describe(record.state)
        return ConversationOut(
            id=record.id,
            status=record.status,
            plan_id=record.plan_id,
            messages=[ChatMessage(**m) for m in record.messages],
            collected=[CollectedItem(**c) for c in view["collected"]],
            missing=view["missing"],
            ready=view["ready"],
            options=view["options"],
        )

    def run_turn(user: User, record: ConversationRecord, text: str) -> list[str]:
        """Processes one customer message and returns the SSE frames to stream back."""
        state = {"slots": dict(record.state["slots"]), "focus": record.state.get("focus")}
        messages = [*record.messages, {"role": "user", "content": text}]
        plan_id: str | None = None

        filled: list[str] = []
        llm = get_llm(settings)
        if llm is not None:
            try:
                filled = intake.absorb(state, intake_llm.extract(llm, text))
            except Exception:
                log.exception("intake extraction failed; using the scripted questions")
        elif not state["slots"]:
            # Offline: read what a free-text first message clearly says, such as the home-page prompt.
            filled = intake.absorb(state, intake.extract_offline(text))

        if filled:
            reply, action = intake.reply_after_absorb(state)
        else:
            state, reply, action = intake.step(state, text)

        if action == "confirm":
            try:
                created = service.create_plan(user.id, intake.to_brief(state["slots"]))
                plan_id = created.id
                reply = "Your plan is drafted. The budget split is below, and the full call sheet is one click away."
            except InsufficientCredits:
                reply = "You are out of credits, so I can't draft the plan yet. Buy a credit pack, then reply yes."
            except Exception:
                log.exception("planning failed for user %s", user.id)
                reply = "Planning failed on our side, and no credit was used. Reply yes to try again."

        status_value = "planned" if plan_id else ("ready" if intake.is_ready(state) else "collecting")
        messages.append({"role": "assistant", "content": reply})
        service.save_conversation(
            user.id, record.id, state=state, messages=messages, status=status_value, plan_id=plan_id
        )

        view = intake.describe(state)
        frames = [streaming.sse("token", {"text": piece}) for piece in streaming.chunk_text(reply)]
        frames.append(
            streaming.sse(
                "state",
                {
                    "status": status_value,
                    "collected": view["collected"],
                    "missing": view["missing"],
                    "ready": view["ready"],
                    "options": view["options"],
                },
            )
        )
        if status_value == "ready" and action == "ready":
            frames.append(streaming.sse("ready", {}))
        if plan_id:
            frames.append(streaming.sse("plan_created", {"plan_id": plan_id}))
        frames.append(streaming.sse("done", {"conversation_id": record.id, "status": status_value}))
        return frames

    @app.get("/chat/conversations", response_model=list[ConversationSummary])
    def list_conversations(user: CurrentUser) -> list[ConversationSummary]:
        return [
            ConversationSummary(
                id=record.id,
                title=intake.title_for(record.state, record.messages),
                status=record.status,
                plan_id=record.plan_id,
                updated_at=record.updated_at.isoformat() if record.updated_at else None,
                progress=intake.progress(record.state),
            )
            # Opening "New event" saves an empty conversation. Only list chats the customer has written in.
            for record in service.list_conversations(user.id)
            if any(message.get("role") == "user" for message in record.messages)
        ]

    @app.post("/chat/conversations", response_model=ConversationOut, status_code=201)
    def start_conversation(user: CurrentUser) -> ConversationOut:
        state, greeting = intake.start()
        conversation_id = service.start_conversation(user.id, state, [{"role": "assistant", "content": greeting}])
        return conversation_out(service.get_conversation(user.id, conversation_id))

    @app.get("/chat/conversations/{conversation_id}", response_model=ConversationOut)
    def get_conversation(conversation_id: str, user: CurrentUser) -> ConversationOut:
        try:
            record = service.get_conversation(user.id, conversation_id)
        except NotFound:
            raise HTTPException(status_code=404, detail="Conversation not found") from None
        return conversation_out(record)

    @app.post("/chat/conversations/{conversation_id}/messages")
    def send_message(conversation_id: str, body: MessageIn, user: CurrentUser) -> StreamingResponse:
        try:
            record = service.get_conversation(user.id, conversation_id)
        except NotFound:
            raise HTTPException(status_code=404, detail="Conversation not found") from None
        if record.status == "planned":
            raise HTTPException(status_code=409, detail="This conversation already produced a plan. Start a new chat.")
        frames = run_turn(user, record, body.content.strip())
        return StreamingResponse(
            iter(frames),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # Billing ------------------------------------------------------------

    @app.get("/billing/packs", response_model=list[PackResponse])
    def packs() -> list[PackResponse]:
        return [
            PackResponse(key=p.key, name=p.name, credits=p.credits, price_inr=p.price_cents / 100)
            for p in PACKS.values()
        ]

    @app.post("/billing/checkout", response_model=CheckoutResponse)
    def checkout(body: CheckoutRequest, user: CurrentUser) -> CheckoutResponse:
        pack = PACKS.get(body.pack)
        if pack is None:
            raise HTTPException(status_code=422, detail="Unknown credit pack")
        try:
            url = create_checkout_url(settings, user_id=user.id, email=user.email, pack=pack)
        except BillingNotConfigured:
            raise HTTPException(status_code=503, detail="Payments are not configured") from None
        return CheckoutResponse(url=url)

    @app.post("/billing/webhook", status_code=200)
    async def stripe_webhook(
        request: Request,
        stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
    ) -> dict[str, bool]:
        payload = await request.body()
        try:
            event = verify_webhook(settings, payload, stripe_signature)
        except BillingNotConfigured:
            raise HTTPException(status_code=503, detail="Payments are not configured") from None
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid signature") from None

        if event["type"] == "checkout.session.completed":
            obj = event["data"]["object"]
            if obj.get("payment_status") == "paid":
                metadata = obj.get("metadata", {})
                service.grant_credits(
                    stripe_session_id=obj["id"],
                    user_id=int(metadata["user_id"]),
                    credits=int(metadata["credits"]),
                    amount_cents=int(obj.get("amount_total") or 0),
                )
        return {"received": True}

    return app


def get_app() -> FastAPI:
    """Entry point for `uvicorn event_planner.api:get_app --factory`."""
    return create_app()
