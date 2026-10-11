"""Deterministic fallback reports used when no LLM is configured.

Each role gets a fixed share of the cost ceiling, and the schedule is built
from the event duration. The output has the same shape as the LLM output.
"""

from __future__ import annotations

import math

from .models import AgentReport, EventBrief, Role
from .money import inr

# Share of the cost ceiling each role may spend. The rest is an unallocated reserve.
SHARES: dict[str, float] = {
    "logistics": 0.40,
    "marketing": 0.15,
    "budget": 0.02,
    "schedule": 0.08,
    "risk": 0.10,
}


def _clock(minutes: int) -> str:
    return f"{(minutes // 60) % 24:02d}:{minutes % 60:02d}"


def build_agenda(duration_hours: float, start: str = "09:00") -> list[str]:
    """Fill the event window with a registration, keynote, sessions, breaks, and a close."""
    total = round(duration_hours * 60)
    opening = [("Registration & networking", 30), ("Opening keynote", 45)]
    closing = ("Closing & wrap-up", 30)
    remaining = total - sum(m for _, m in opening) - closing[1]

    body: list[tuple[str, int]] = []
    session_no, lunch_done = 1, False
    while remaining >= 60:
        if not lunch_done and session_no == 4 and remaining >= 120:
            body.append(("Lunch break", 60))
            remaining -= 60
            lunch_done = True
        body.append((f"Session {session_no}", 60))
        remaining -= 60
        session_no += 1
        if remaining >= 75:
            body.append(("Break", 15))
            remaining -= 15
    if remaining > 0:
        body.append(("Open networking", remaining))

    hour, minute = map(int, start.split(":"))
    cursor = hour * 60 + minute
    lines: list[str] = []
    for title, minutes in [*opening, *body, closing]:
        lines.append(f"{_clock(cursor)}-{_clock(cursor + minutes)} {title}")
        cursor += minutes
    return lines


def _venue_requirements(brief: EventBrief) -> list[str]:
    """Turns the customer's venue needs (from the intake chat) into a checklist line."""
    needs = {"ac": "AC", "non_ac": "non-AC", "either": None}[brief.ac_preference]
    items = [needs] if needs else []
    if brief.wifi:
        items.append("Wi-Fi")
    if brief.extra_rooms:
        items.append("extra rooms")
    if brief.restrooms:
        items.append("restrooms")
    lines = []
    if items:
        lines.append("Venue must have: " + ", ".join(items))
    if brief.services:
        lines.append("Vendors to book: " + ", ".join(s.replace("_", " ") for s in brief.services))
    return lines


def heuristic_report(role: Role, brief: EventBrief, ceiling: float, feedback: list[str]) -> AgentReport:
    allowed = round(ceiling * SHARES[role], 2)
    note = " Scope and spend were tightened to the revised ceiling." if feedback else ""
    capacity = math.ceil(brief.attendees * 1.1)
    city = brief.city or "the target city"

    if role == "logistics":
        return AgentReport(
            role=role,
            summary=(
                f"Secure a venue in {city} for about {brief.attendees} attendees "
                f"(capacity {capacity} with a 10% buffer), plus catering and AV, within {inr(allowed)}.{note}"
            ),
            recommendations=[
                f"Shortlist three venues with capacity of at least {capacity}",
                f"Budget catering at roughly ₹1,200 per head per meal for {brief.attendees} attendees",
                "Confirm accessibility, Wi-Fi, and AV on every shortlisted venue",
                *_venue_requirements(brief),
            ],
            timeline=[
                "T-8 weeks: shortlist and tour venues",
                "T-4 weeks: sign venue and catering contracts",
                "T-1 week: confirm final headcount with the venue",
                "Event day, 2 hours before start: venue setup and AV check",
            ],
            estimated_cost_inr=allowed,
        )
    if role == "budget":
        return AgentReport(
            role=role,
            summary=(
                f"Ceiling {inr(ceiling)} of the {inr(brief.budget_inr)} budget: "
                f"75% allocated across roles, 25% held as reserve.{note}"
            ),
            recommendations=[
                "Review spend weekly against each role's allocation",
                "Keep the unallocated reserve for overruns, not for scope creep",
            ],
            timeline=["T-8 weeks: approve budget", "T-2 weeks: freeze line items"],
            estimated_cost_inr=allowed,
        )
    if role == "marketing":
        return AgentReport(
            role=role,
            summary=(
                f"Promote the {brief.event_type} to fill {brief.attendees} seats, "
                f"with a waitlist once registrations reach capacity.{note}"
            ),
            recommendations=[
                "Launch a registration page with a live seat counter",
                "Post on LinkedIn and send to existing mailing lists",
                "Send reminders at T-7 days and T-1 day to reduce no-shows",
            ],
            timeline=[
                "T-6 weeks: announce the event",
                "T-3 weeks: speaker spotlight posts",
                "T-1 week: reminder campaign",
            ],
            estimated_cost_inr=allowed,
            risks=["Registrations convert below target if the announcement is late"],
        )
    if role == "schedule":
        agenda = build_agenda(brief.duration_hours)
        sessions = sum(1 for line in agenda if "Session" in line)
        return AgentReport(
            role=role,
            summary=f"{brief.duration_hours:g}-hour program with {sessions} sessions.{note}",
            recommendations=[
                "Confirm a speaker for every session slot",
                "Publish the agenda two weeks before the event",
            ],
            timeline=agenda,
            estimated_cost_inr=allowed,
        )
    return AgentReport(
        role=role,
        summary=f"Contingency plan for {brief.attendees} attendees, with a reserve of {inr(allowed)}.{note}",
        recommendations=[
            "Hold a backup speaker and a spare AV kit",
            "Assign one on-site owner per role",
        ],
        timeline=["T-2 weeks: risk review with all roles", "Event day: on-site runbook walkthrough"],
        estimated_cost_inr=allowed,
        risks=[
            "A speaker or facilitator cancels",
            f"No-shows reduce attendance; overbook to {capacity} registrations",
            "Venue or AV failure on the day",
            *(["Low budget per attendee forces scope cuts"] if brief.budget_inr / brief.attendees < 2000 else []),
        ],
    )
