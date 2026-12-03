"""Conversational intake: collects a complete event brief one question at a time.

The engine is deterministic and works offline. It asks the questions in ORDER,
parses each answer, and stops when every required detail is known. When an
LLM is configured, `intake_llm.extract` can fill several details from one
message; the engine itself still decides what to ask next.

State is a plain dict so it can be stored as JSON:
    {"slots": {<key>: <value>, ...}, "focus": <key or None>}
"""

from __future__ import annotations

import re
from typing import Any

from .models import EventBrief
from .money import inr

SERVICES = ("photography", "speakers", "dj", "food", "return_gifts")
SERVICE_LABELS = {
    "photography": "photography",
    "speakers": "speakers",
    "dj": "DJ",
    "food": "food",
    "return_gifts": "return gifts",
}

# Slots are asked in this order. The last two accept "skip".
ORDER = [
    "event_type",
    "objective",
    "location",
    "attendees",
    "budget",
    "decor_budget",
    "schedule",
    "services",
    "filters",
    "customizations",
]
SKIPPABLE = {"decor_budget", "customizations"}

LABELS = {
    "event_type": "Event",
    "objective": "Goal",
    "location": "Location",
    "attendees": "Attendees",
    "budget": "Total budget",
    "decor_budget": "Decor budget",
    "schedule": "Schedule",
    "services": "Services",
    "filters": "Venue needs",
    "customizations": "Customizations",
}

QUESTIONS = {
    "event_type": "What kind of event are you planning? For example a workshop, conference, college fest, or meetup.",
    "objective": "What should the event achieve? One sentence on what attendees should leave with.",
    "location": "Where will it be held? A city or area is enough.",
    "attendees": "How many attendees or participants do you expect?",
    "budget": "What is the total budget? Give an amount in rupees, for example 500000 or 5 lakh.",
    "decor_budget": "How much of that is for decor? Reply with an amount, or skip.",
    "schedule": "How long is the event? Tell me the number of days and hours per day, for example 2 days, 6 hours a day.",
    "services": "Which of these do you need: photography, speakers, DJ, food, return gifts? List them, or reply none.",
    "filters": "What does the venue need? Mention AC or non-AC, Wi-Fi, extra rooms, and restrooms. Reply with what applies, or none.",
    "customizations": "Anything special to include, such as a theme, VIP guests, or a dress code? Reply with details, or skip.",
}

HINTS = {
    "event_type": "I did not catch the event type. Please describe it in a few words.",
    "objective": "Could you describe the goal in a little more detail?",
    "location": "Please give a city or area.",
    "attendees": "I need a number of people, for example 150.",
    "budget": "I need a positive amount, for example 50000 or 50k.",
    "decor_budget": "Give a decor amount such as 5000, or reply skip.",
    "schedule": "Give the number of days and hours, for example 1 day, 8 hours.",
    "services": "Name the services you need, or reply none.",
    "filters": "Mention what applies, or reply none.",
    "customizations": "Describe the details, or reply skip.",
}

ACKNOWLEDGEMENT = "Got it."
GREETING = "Hi, I'm Planpulse. I'll gather the details for your event, then draft the plan. Let's start. "

NONE_WORDS = {"none", "no", "nothing", "nope", "skip", "n/a", "na"}
CONFIRM_RE = re.compile(r"^(yes|yep|yeah|confirm|draft|go ahead|looks good|sounds good|ok|okay|do it|please do)\b", re.I)
EDIT_RE = re.compile(r"^(change|edit|update)\b", re.I)
EDIT_TARGETS = [
    (r"event|type", "event_type"),
    (r"goal|objective|purpose", "objective"),
    (r"location|city|venue|where", "location"),
    (r"attendee|people|guest|participant|how many", "attendees"),
    (r"decor", "decor_budget"),
    (r"budget", "budget"),
    (r"schedule|days?|hours?|duration", "schedule"),
    (r"service|photo|speaker|dj|food|gift", "services"),
    (r"ac|wi-?fi|room|restroom|filter", "filters"),
    (r"custom|theme|dress|special", "customizations"),
]


# Parsing helpers -------------------------------------------------------------


def _number(text: str) -> float | None:
    match = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|m|million|lakhs?|crores?)?\b", text.lower())
    if not match:
        return None
    multiplier = {
        "k": 1e3,
        "thousand": 1e3,
        "m": 1e6,
        "million": 1e6,
        "lakh": 1e5,
        "lakhs": 1e5,
        "crore": 1e7,
        "crores": 1e7,
    }.get(match.group(2) or "", 1.0)
    return float(match.group(1).replace(",", "")) * multiplier


GENERIC_EVENT_WORDS = {"event", "events", "function", "party", "program", "programme", "thing", "meeting"}


def _parse_event_type(text: str, slots: dict) -> tuple[Any, str | None]:
    value = text.strip()
    if value.lower() in GENERIC_EVENT_WORDS:
        return None, "That is a bit general. Is it a workshop, conference, fest, meetup, dinner, or something else?"
    if 2 <= len(value) <= 80:
        return value, None
    return None, HINTS["event_type"]


def _parse_objective(text: str, slots: dict) -> tuple[Any, str | None]:
    value = text.strip()
    if value.lower() in NONE_WORDS:
        return None, "The goal shapes the agenda, so give me a short sentence, such as 'learn to build agents'."
    if len(value.split()) < 3 or len(value) > 500:
        return None, "Could you say a little more? In a few words, what should attendees leave with?"
    return value, None


def _parse_location(text: str, slots: dict) -> tuple[Any, str | None]:
    value = text.strip()
    if 2 <= len(value) <= 120 and re.search(r"[A-Za-z]{2,}", value):
        return value, None
    return None, HINTS["location"]


def _parse_attendees(text: str, slots: dict) -> tuple[Any, str | None]:
    number = _number(text)
    if number is not None and 1 <= number <= 100_000:
        return int(number), None
    return None, HINTS["attendees"]


def _parse_budget(text: str, slots: dict) -> tuple[Any, str | None]:
    number = _number(text)
    if number is not None and number > 0:
        return float(number), None
    return None, HINTS["budget"]


def _parse_decor(text: str, slots: dict) -> tuple[Any, str | None]:
    if text.strip().lower() in NONE_WORDS:
        return 0.0, None
    number = _number(text)
    if number is None or number < 0:
        return None, HINTS["decor_budget"]
    if "budget" in slots and number > slots["budget"]:
        return None, "Decor cannot cost more than the total budget. What is the decor amount?"
    return float(number), None


def parse_schedule(text: str) -> dict | None:
    lowered = text.lower()
    days = re.search(r"(\d+)\s*(?:days?|d)\b", lowered)
    hours = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", lowered)
    if not days and not hours:
        bare = re.search(r"\d+(?:\.\d+)?", lowered)
        if not bare:
            return None
        return {"days": 1, "hours_per_day": float(bare.group())}
    return {
        "days": int(days.group(1)) if days else 1,
        "hours_per_day": float(hours.group(1)) if hours else 8.0,
    }


def _parse_schedule(text: str, slots: dict) -> tuple[Any, str | None]:
    schedule = parse_schedule(text)
    if schedule is None:
        return None, HINTS["schedule"]
    total = schedule["days"] * schedule["hours_per_day"]
    if not (1 <= schedule["days"] <= 30 and 1 <= schedule["hours_per_day"] <= 24 and 2 <= total <= 240):
        return None, "That schedule is outside what I can plan: 2 to 240 hours in total, up to 24 hours a day."
    return schedule, None


SERVICE_KEYWORDS = {
    "photography": r"photo|videograph|camera",
    "speakers": r"speaker|keynote|panel",
    "dj": r"\bdj\b|music",
    "food": r"food|catering|meal|snack|lunch|dinner|tea",
    "return_gifts": r"gift|souvenir|return",
}


def _parse_services(text: str, slots: dict) -> tuple[Any, str | None]:
    lowered = text.strip().lower()
    if lowered in NONE_WORDS:
        return [], None
    chosen = [name for name in SERVICES if re.search(SERVICE_KEYWORDS[name], lowered)]
    if chosen:
        return chosen, None
    return None, HINTS["services"]


def parse_filters(text: str) -> dict:
    lowered = text.lower()
    if re.search(r"non[\s-]?ac|no ac|without ac", lowered):
        ac = "non_ac"
    elif re.search(r"\bac\b|air[\s-]?condition", lowered):
        ac = "ac"
    else:
        ac = "either"
    return {
        "ac_preference": ac,
        "wifi": bool(re.search(r"wi[\s-]?fi|internet", lowered)),
        "extra_rooms": bool(re.search(r"extra room|breakout|green room|side room", lowered)),
        "restrooms": bool(re.search(r"restroom|washroom|toilet|bathroom", lowered)),
    }


def _parse_filters(text: str, slots: dict) -> tuple[Any, str | None]:
    # Any answer is valid here: "none" simply means no special needs.
    return parse_filters(text), None


def _parse_customizations(text: str, slots: dict) -> tuple[Any, str | None]:
    lowered = text.strip().lower()
    if lowered in NONE_WORDS:
        return "", None
    return text.strip()[:1000], None


PARSERS = {
    "event_type": _parse_event_type,
    "objective": _parse_objective,
    "location": _parse_location,
    "attendees": _parse_attendees,
    "budget": _parse_budget,
    "decor_budget": _parse_decor,
    "schedule": _parse_schedule,
    "services": _parse_services,
    "filters": _parse_filters,
    "customizations": _parse_customizations,
}


# State machine ----------------------------------------------------------------


def next_missing(slots: dict) -> str | None:
    return next((key for key in ORDER if key not in slots), None)


def current_slot(state: dict) -> str | None:
    focus = state.get("focus")
    if focus and focus not in state["slots"]:
        return focus
    return next_missing(state["slots"])


def is_ready(state: dict) -> bool:
    return current_slot(state) is None


def start() -> tuple[dict, str]:
    state: dict = {"slots": {}, "focus": None}
    return state, GREETING + QUESTIONS[ORDER[0]]


def _edit_target(text: str) -> str | None:
    lowered = text.lower()
    for pattern, slot in EDIT_TARGETS:
        if re.search(pattern, lowered):
            return slot
    return None


def _summary(slots: dict) -> str:
    schedule = slots["schedule"]
    services = ", ".join(SERVICE_LABELS[s] for s in slots["services"]) or "none"
    decor = slots.get("decor_budget", 0)
    lines = [
        "Here is what I have:",
        f"- Event: {slots['event_type']}. Goal: {slots['objective']}",
        f"- Location: {slots['location']}",
        f"- Attendees: {slots['attendees']}",
        f"- Budget: {inr(slots['budget'])} total, {inr(decor)} for decor",
        f"- Schedule: {schedule['days']} day(s), {schedule['hours_per_day']:g} hours a day",
        f"- Services: {services}",
        f"- Venue: {_venue_text(slots['filters'])}",
    ]
    if slots.get("customizations"):
        lines.append(f"- Customizations: {slots['customizations']}")
    lines.append("")
    lines.append(
        "Shall I draft the plan? It uses one credit. Reply yes to draft it, or say \"change budget\" to edit any item."
    )
    return "\n".join(lines)


def step(state: dict, text: str) -> tuple[dict, str, str]:
    """Advance the conversation by one customer message.

    Returns (new_state, reply, action). Action is "continue", "ready" (all details
    are in and the summary was just shown), or "confirm" (the customer agreed to
    draft the plan).
    """
    text = text.strip()
    if is_ready(state):
        if CONFIRM_RE.match(text):
            return state, "Drafting your plan now.", "confirm"
        target = _edit_target(text) if EDIT_RE.match(text) else None
        if target:
            state["slots"].pop(target, None)
            state["focus"] = target
            return state, QUESTIONS[target], "continue"
        return state, "Reply yes to draft the plan, or say \"change budget\" to edit an item.", "continue"

    if EDIT_RE.match(text):
        target = _edit_target(text)
        if target:
            state["slots"].pop(target, None)
            state["focus"] = target
            return state, f"Sure. {QUESTIONS[target]}", "continue"

    slot = current_slot(state)
    value, hint = PARSERS[slot](text, state["slots"])
    if hint:
        return state, f"{hint} {QUESTIONS[slot]}", "continue"

    state["slots"][slot] = value
    state["focus"] = None
    nxt = current_slot(state)
    if nxt is None:
        return state, _summary(state["slots"]), "ready"
    return state, f"{ACKNOWLEDGEMENT} {QUESTIONS[nxt]}", "continue"


def absorb(state: dict, values: dict) -> list[str]:
    """Fills slots the customer mentioned in one message (from the LLM extractor).

    Only empty slots are filled, so a stray mention never overwrites an answer.
    Returns the slot keys that were filled.
    """
    filled = []
    for key, value in values.items():
        if key in state["slots"] or key not in PARSERS or value in (None, "", []):
            continue
        state["slots"][key] = value
        filled.append(key)
    return filled


def reply_after_absorb(state: dict) -> tuple[str, str]:
    """The next message once the LLM has filled slots from a free-text message."""
    if is_ready(state):
        return _summary(state["slots"]), "ready"
    return f"{ACKNOWLEDGEMENT} {QUESTIONS[current_slot(state)]}", "continue"


def title_for(state: dict, messages: list) -> str:
    """A short label for the sidebar: the event type once known, otherwise the first thing the customer said."""
    event_type = state.get("slots", {}).get("event_type")
    if event_type:
        return event_type[:60]
    first_user = next((m["content"] for m in messages if m.get("role") == "user"), None)
    if first_user:
        return first_user[:60]
    return "New plan"


def describe(state: dict) -> dict:
    """Shape the state for the UI: what is collected, what is missing, and the quick-reply options."""
    slots = state["slots"]
    collected = []
    for key in ORDER:
        if key not in slots:
            continue
        collected.append({"key": key, "label": LABELS[key], "value": _display(key, slots[key])})
    missing = [LABELS[key] for key in ORDER if key not in slots]
    return {
        "collected": collected,
        "missing": missing,
        "ready": is_ready(state),
        "options": current_options(state),
    }


# Quick-reply options shown under each question. The customer can always type a custom answer instead.
# "multi" options are toggled in the UI and sent together as one comma-separated answer.
OPTIONS: dict[str, dict] = {
    "event_type": {
        "mode": "single",
        "kind": "cards",
        "choices": ["Workshop", "Conference", "College fest", "Meetup", "Hackathon", "Webinar"],
    },
    "location": {
        "mode": "single",
        "kind": "cards",
        "choices": ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Online"],
    },
    "attendees": {"mode": "stepper", "choices": ["50", "150", "350", "500"], "min": 1, "max": 100_000, "step": 10},
    "budget": {
        "mode": "slider",
        "choices": ["10000", "50000", "100000", "250000"],
        "min": 10_000,
        "max": 1_000_000,
        "step": 5_000,
    },
    "decor_budget": {"mode": "single", "choices": ["Skip", "5000", "10000", "25000"]},
    "schedule": {
        "mode": "single",
        "choices": ["1 day, 8 hours", "1 day, 4 hours", "2 days, 6 hours a day", "3 days, 8 hours a day"],
    },
    "services": {
        "mode": "multi",
        "choices": ["Photography", "Speakers", "DJ", "Food", "Return gifts", "None"],
    },
    "filters": {
        "mode": "multi",
        "choices": ["AC", "Non-AC", "Wi-Fi", "Extra rooms", "Restrooms", "None"],
    },
    "customizations": {"mode": "single", "choices": ["Skip"]},
}


def _option_label(slot: str, choice: str) -> str:
    """Money choices are shown as rupee amounts; the value stays a plain number for the parser."""
    if slot in ("budget", "decor_budget") and choice.isdigit():
        return inr(float(choice))
    return choice


def current_options(state: dict) -> dict | None:
    """Quick-reply options for the question being asked, or None when nothing is being asked."""
    slot = current_slot(state)
    if slot is None or slot not in OPTIONS:
        return None
    spec = OPTIONS[slot]
    options = {
        "mode": spec["mode"],
        "kind": spec.get("kind", "chips"),
        "choices": [{"label": _option_label(slot, choice), "value": choice} for choice in spec["choices"]],
    }
    for key in ("min", "max", "step"):
        if key in spec:
            options[key] = spec[key]
    return options


def progress(state: dict) -> int:
    """Percent of the brief collected, for the rail and the inspector."""
    return round(100 * len(state.get("slots", {})) / len(ORDER))


def _display(key: str, value: Any) -> str:
    if key == "budget" or key == "decor_budget":
        return f"{inr(value)}"
    if key == "schedule":
        return f"{value['days']} day(s), {value['hours_per_day']:g} hours a day"
    if key == "services":
        return ", ".join(SERVICE_LABELS[s] for s in value) or "none"
    if key == "filters":
        return _venue_text(value)
    if key == "customizations":
        return value or "none"
    return str(value)


def _venue_text(filters: dict) -> str:
    parts = [{"ac": "AC", "non_ac": "non-AC", "either": "AC or non-AC"}[filters["ac_preference"]]]
    if filters["wifi"]:
        parts.append("Wi-Fi")
    if filters["extra_rooms"]:
        parts.append("extra rooms")
    if filters["restrooms"]:
        parts.append("restrooms")
    return ", ".join(parts)


def to_brief(slots: dict) -> EventBrief:
    schedule = slots["schedule"]
    return EventBrief(
        event_type=slots["event_type"],
        objective=slots["objective"],
        attendees=slots["attendees"],
        budget_inr=slots["budget"],
        duration_hours=schedule["days"] * schedule["hours_per_day"],
        city=slots["location"],
        decor_budget_inr=slots.get("decor_budget"),
        services=slots["services"],
        customizations=slots.get("customizations") or None,
        **slots["filters"],
    )


# Offline reading of a free-text first message, such as the home-page prompt
# "A one-day AI workshop for 150 people in Pune". Only fills what it can read clearly.
EVENT_WORDS = (
    "workshop|conference|expo|fest|meetup|hackathon|webinar|dinner|gala|offsite|launch|summit|party|retreat|"
    "seminar|bootcamp|concert|wedding|reception|sprint"
)


def extract_offline(text: str) -> dict[str, Any]:
    lowered = text.lower()
    values: dict[str, Any] = {}

    match = re.search(rf"((?:[\w&/-]+\s+){{0,3}})({EVENT_WORDS})\b", lowered)
    if match:
        # Read the words from the original text so acronyms like "AI" keep their capitals.
        original = text[match.start(1) : match.end(2)].split()
        words = [w for w in original if w.lower() not in {"a", "an", "the", "our", "my"}]
        words = [w for w in words if not re.search(r"\d|day|hour", w.lower())]
        label = " ".join(words)
        values["event_type"] = label[:1].upper() + label[1:] if label[:1].islower() else label

    people = re.search(r"(\d[\d,]*)\s*(?:\+\s*)?(?:people|persons|participants|attendees|guests|students|pax|delegates|members|vips)", lowered)
    if people:
        values["attendees"] = int(people.group(1).replace(",", ""))

    days = re.search(r"(\d+)\s*days?\b", lowered) or re.search(r"\b(one|two|three)-day\b", lowered)
    hours = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\b", lowered)
    if days or hours or "one-day" in lowered:
        day_count = 1
        if days:
            day_count = int(days.group(1)) if days.group(1).isdigit() else {"one": 1, "two": 2, "three": 3}[days.group(1)]
        values["schedule"] = {"days": day_count, "hours_per_day": float(hours.group(1)) if hours else 8.0}

    place = re.search(r"\bin ([A-Z][\w]+(?: [A-Z][\w]+)?)", text)
    if place:
        values["location"] = place.group(1)

    money = re.search(r"(?:budget|rs\.?|inr|₹)\s*(\d[\d,.]*)\s*(k|lakhs?|crores?|m|million)?", lowered)
    if money:
        multiplier = {"k": 1e3, "lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7, "m": 1e6, "million": 1e6}.get(
            money.group(2) or "", 1.0
        )
        values["budget"] = float(money.group(1).replace(",", "")) * multiplier
    return values
