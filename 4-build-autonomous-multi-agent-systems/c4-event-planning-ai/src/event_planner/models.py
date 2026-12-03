"""Pydantic models shared by the graph, the API and the CLI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["logistics", "budget", "marketing", "schedule", "risk"]
ROLES: tuple[Role, ...] = ("logistics", "budget", "marketing", "schedule", "risk")




class EventBrief(BaseModel):
    """What the client asked for. Validated before any agent runs."""

    event_type: str = Field(min_length=2, examples=["workshop"])
    objective: str = Field(min_length=5)
    attendees: int = Field(gt=0, le=100_000)
    budget_inr: float = Field(gt=0)
    duration_hours: float = Field(default=8, ge=2, le=240)
    date: str | None = None
    city: str | None = None
    venue_preference: str | None = None
    decor_budget_inr: float | None = Field(default=None, ge=0)
    services: list[Literal["photography", "speakers", "dj", "food", "return_gifts"]] = Field(default_factory=list)
    customizations: str | None = None
    ac_preference: Literal["ac", "non_ac", "either"] = "either"
    wifi: bool = False
    extra_rooms: bool = False
    restrooms: bool = False


class AgentReport(BaseModel):
    """One specialist's contribution to the plan."""

    role: Role
    summary: str
    recommendations: list[str] = Field(default_factory=list)
    timeline: list[str] = Field(default_factory=list)
    estimated_cost_inr: float = Field(default=0, ge=0)
    risks: list[str] = Field(default_factory=list)


class Reflection(BaseModel):
    """Verdict from the reflection step on the current draft."""

    approved: bool
    issues: list[str] = Field(default_factory=list)


class Blueprint(BaseModel):
    """The final, synthesized event execution plan."""

    status: Literal["ready", "ready_with_warnings", "needs_revision"]
    brief: EventBrief
    strategy: str
    budget_allocation: dict[str, float]
    total_cost_inr: float
    budget_remaining_inr: float
    schedule: list[str]
    preparation_timeline: list[str]
    risks: list[str]
    conflicts: list[str]
    iterations: int
    sections: dict[str, AgentReport]
