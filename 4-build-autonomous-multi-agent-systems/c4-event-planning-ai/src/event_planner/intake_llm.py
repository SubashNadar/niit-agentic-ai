"""Optional LLM extraction for intake.

When a model is configured, a customer can answer several questions in one
message ("AI workshop in Pune for 200 people, 50k budget, 2 days of 6 hours").
The model returns structured fields, which are converted to the same slot
values the deterministic parsers produce. Any out-of-range value is dropped,
so a bad extraction can't produce an invalid brief.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from .intake import SERVICES

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You extract event-planning details from one customer message. "
    "Only fill a field when the customer states it explicitly in this message. "
    "Leave everything else null. Services must be a subset of: photography, speakers, dj, food, return_gifts. "
    "Amounts are in Indian rupees (INR). days and hours_per_day describe the event length."
)


class Extraction(BaseModel):
    event_type: str | None = None
    objective: str | None = None
    location: str | None = None
    attendees: int | None = None
    budget: float | None = None
    decor_budget: float | None = None
    days: int | None = None
    hours_per_day: float | None = None
    services: list[str] = []
    ac_preference: Literal["ac", "non_ac", "either"] | None = None
    wifi: bool | None = None
    extra_rooms: bool | None = None
    restrooms: bool | None = None
    customizations: str | None = None


def _valid(value: Any, check) -> bool:
    try:
        return bool(check(value))
    except (TypeError, ValueError):
        return False


def to_slot_values(extraction: Extraction) -> dict[str, Any]:
    """Converts an extraction into slot values, dropping anything out of range."""
    values: dict[str, Any] = {}

    if extraction.event_type and _valid(extraction.event_type, lambda v: 2 <= len(v.strip()) <= 80):
        values["event_type"] = extraction.event_type.strip()
    if extraction.objective and _valid(extraction.objective, lambda v: 5 <= len(v.strip()) <= 500):
        values["objective"] = extraction.objective.strip()
    if extraction.location and _valid(extraction.location, lambda v: 2 <= len(v.strip()) <= 120):
        values["location"] = extraction.location.strip()
    if extraction.attendees is not None and _valid(extraction.attendees, lambda v: 1 <= v <= 100_000):
        values["attendees"] = extraction.attendees
    if extraction.budget is not None and _valid(extraction.budget, lambda v: v > 0):
        values["budget"] = float(extraction.budget)
    if extraction.decor_budget is not None and _valid(extraction.decor_budget, lambda v: v >= 0):
        values["decor_budget"] = float(extraction.decor_budget)

    if extraction.days is not None or extraction.hours_per_day is not None:
        days = extraction.days or 1
        hours = float(extraction.hours_per_day or 8)
        if 1 <= days <= 30 and 1 <= hours <= 24 and 2 <= days * hours <= 240:
            values["schedule"] = {"days": days, "hours_per_day": hours}

    services = [s for s in extraction.services if s in SERVICES]
    if services:
        values["services"] = services

    if any(v is not None for v in (extraction.ac_preference, extraction.wifi, extraction.extra_rooms, extraction.restrooms)):
        values["filters"] = {
            "ac_preference": extraction.ac_preference or "either",
            "wifi": bool(extraction.wifi),
            "extra_rooms": bool(extraction.extra_rooms),
            "restrooms": bool(extraction.restrooms),
        }

    if extraction.customizations:
        values["customizations"] = extraction.customizations.strip()[:1000]
    return values


def extract(llm: BaseChatModel, text: str) -> dict[str, Any]:
    result = llm.with_structured_output(Extraction).invoke(
        [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=json.dumps({"message": text}))]
    )
    return to_slot_values(result)
