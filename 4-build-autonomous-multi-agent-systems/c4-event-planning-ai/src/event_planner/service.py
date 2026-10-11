"""Business logic: accounts, credits, and persisted plans.

Credit handling: a credit is reserved with a conditional UPDATE before the
planner runs, and refunded if planning fails. Two concurrent requests can
never spend the same last credit.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from .db import IntakeConversation, Plan, Purchase, User
from .graph import EventPlanner
from .models import Blueprint, EventBrief
from .security import hash_password, verify_password

log = logging.getLogger(__name__)


class EmailTaken(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InsufficientCredits(Exception):
    pass


class NotFound(Exception):
    pass


@dataclass(frozen=True)
class PlanRecord:
    id: str
    owner_id: int
    blueprint: Blueprint


@dataclass(frozen=True)
class ConversationRecord:
    id: str
    state: dict
    messages: list
    status: str
    plan_id: str | None
    updated_at: datetime | None = None


class PlanningService:
    def __init__(self, session_factory: sessionmaker[Session], planner: EventPlanner) -> None:
        self._sessions = session_factory
        self._planner = planner

    # Accounts -------------------------------------------------------------

    def signup(self, email: str, password: str) -> User:
        email = email.strip().lower()
        with self._sessions() as session:
            if session.scalar(select(User).where(User.email == email)):
                raise EmailTaken(email)
            user = User(email=email, password_hash=hash_password(password), credits=1)
            session.add(user)
            session.commit()
            session.refresh(user)
            return user

    def authenticate(self, email: str, password: str) -> User:
        with self._sessions() as session:
            user = session.scalar(select(User).where(User.email == email.strip().lower()))
            if user is None or not verify_password(password, user.password_hash):
                raise InvalidCredentials()
            return user

    def get_user(self, user_id: int) -> User | None:
        with self._sessions() as session:
            return session.get(User, user_id)

    # Credits --------------------------------------------------------------

    @staticmethod
    def _reserve_credit(session: Session, user_id: int) -> None:
        result = session.execute(
            update(User).where(User.id == user_id, User.credits >= 1).values(credits=User.credits - 1)
        )
        if result.rowcount != 1:
            raise InsufficientCredits()

    @staticmethod
    def _refund_credit(session: Session, user_id: int) -> None:
        session.execute(update(User).where(User.id == user_id).values(credits=User.credits + 1))

    def grant_credits(self, *, stripe_session_id: str, user_id: int, credits: int, amount_cents: int) -> bool:
        """Adds credits once per Stripe session. Returns False if this session was already processed."""
        with self._sessions() as session:
            if session.get(Purchase, stripe_session_id) is not None:
                return False
            session.add(
                Purchase(
                    stripe_session_id=stripe_session_id,
                    user_id=user_id,
                    credits=credits,
                    amount_cents=amount_cents,
                )
            )
            session.execute(update(User).where(User.id == user_id).values(credits=User.credits + credits))
            session.commit()
            return True

    # Plans ----------------------------------------------------------------

    def _run_paid(self, user_id: int, brief: EventBrief) -> Blueprint:
        """Reserve one credit, plan, and refund the credit if planning fails."""
        with self._sessions() as session:
            self._reserve_credit(session, user_id)
            session.commit()
        try:
            return self._planner.plan(brief)
        except Exception:
            log.exception("planning failed for user %s; refunding credit", user_id)
            with self._sessions() as session:
                self._refund_credit(session, user_id)
                session.commit()
            raise

    def create_plan(self, user_id: int, brief: EventBrief) -> PlanRecord:
        blueprint = self._run_paid(user_id, brief)
        plan_id = uuid4().hex
        with self._sessions() as session:
            session.add(
                Plan(
                    id=plan_id,
                    owner_id=user_id,
                    brief=brief.model_dump(),
                    blueprint=blueprint.model_dump(),
                    status=blueprint.status,
                )
            )
            session.commit()
        return PlanRecord(id=plan_id, owner_id=user_id, blueprint=blueprint)

    def adjust_plan(self, user_id: int, plan_id: str, changes: dict) -> PlanRecord:
        current = self.get_plan(user_id, plan_id)
        brief = EventBrief.model_validate({**current.blueprint.brief.model_dump(), **changes})
        blueprint = self._run_paid(user_id, brief)
        with self._sessions() as session:
            plan = session.get(Plan, plan_id)
            plan.brief = brief.model_dump()
            plan.blueprint = blueprint.model_dump()
            plan.status = blueprint.status
            session.commit()
        return PlanRecord(id=plan_id, owner_id=user_id, blueprint=blueprint)

    def get_plan(self, user_id: int, plan_id: str) -> PlanRecord:
        with self._sessions() as session:
            plan = session.get(Plan, plan_id)
            if plan is None or plan.owner_id != user_id:
                # Same response for "missing" and "someone else's", so IDs can't be probed.
                raise NotFound(plan_id)
            return PlanRecord(id=plan.id, owner_id=plan.owner_id, blueprint=Blueprint.model_validate(plan.blueprint))

    # Intake conversations -------------------------------------------------

    def start_conversation(self, user_id: int, state: dict, messages: list) -> str:
        conversation_id = uuid4().hex
        with self._sessions() as session:
            session.add(
                IntakeConversation(
                    id=conversation_id,
                    owner_id=user_id,
                    state=state,
                    messages=messages,
                    status="collecting",
                )
            )
            session.commit()
        return conversation_id

    def get_conversation(self, user_id: int, conversation_id: str) -> ConversationRecord:
        with self._sessions() as session:
            row = session.get(IntakeConversation, conversation_id)
            if row is None or row.owner_id != user_id:
                raise NotFound(conversation_id)
            return ConversationRecord(
                id=row.id,
                state=row.state,
                messages=row.messages,
                status=row.status,
                plan_id=row.plan_id,
                updated_at=row.updated_at,
            )

    def list_conversations(self, user_id: int, limit: int = 50) -> list[ConversationRecord]:
        with self._sessions() as session:
            rows = session.scalars(
                select(IntakeConversation)
                .where(IntakeConversation.owner_id == user_id)
                .order_by(IntakeConversation.updated_at.desc())
                .limit(limit)
            ).all()
            return [
                ConversationRecord(
                    id=row.id,
                    state=row.state,
                    messages=row.messages,
                    status=row.status,
                    plan_id=row.plan_id,
                    updated_at=row.updated_at,
                )
                for row in rows
            ]

    def save_conversation(
        self, user_id: int, conversation_id: str, *, state: dict, messages: list, status: str, plan_id: str | None
    ) -> None:
        with self._sessions() as session:
            row = session.get(IntakeConversation, conversation_id)
            if row is None or row.owner_id != user_id:
                raise NotFound(conversation_id)
            row.state = state
            row.messages = messages
            row.status = status
            row.plan_id = plan_id
            session.commit()

    def list_plans(self, user_id: int, limit: int = 50) -> list[PlanRecord]:
        with self._sessions() as session:
            rows = session.scalars(
                select(Plan).where(Plan.owner_id == user_id).order_by(Plan.created_at.desc()).limit(limit)
            ).all()
            return [
                PlanRecord(id=row.id, owner_id=row.owner_id, blueprint=Blueprint.model_validate(row.blueprint))
                for row in rows
            ]
