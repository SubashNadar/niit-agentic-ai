"""Intake state-machine tests. Pure logic: no database, no HTTP, no LLM."""

from __future__ import annotations

from event_planner import intake
from event_planner.models import EventBrief

ANSWERS = [
    "AI workshop",
    "Teach teams to build agents with LangGraph",
    "Bengaluru",
    "200",
    "50k",
    "5000",
    "2 days, 6 hours a day",
    "photography and food",
    "AC, wifi, restrooms",
    "no",
]


def run(answers: list[str]):
    state, _ = intake.start()
    reply, action = "", ""
    for answer in answers:
        state, reply, action = intake.step(state, answer)
    return state, reply, action


def test_full_conversation_reaches_ready_and_compiles_a_brief():
    state, reply, action = run(ANSWERS)

    assert action == "ready"
    assert "Shall I draft the plan" in reply
    assert intake.is_ready(state)

    brief = intake.to_brief(state["slots"])
    assert isinstance(brief, EventBrief)
    assert brief.event_type == "AI workshop"
    assert brief.city == "Bengaluru"
    assert brief.attendees == 200
    assert brief.budget_inr == 50_000
    assert brief.decor_budget_inr == 5_000
    assert brief.duration_hours == 12
    assert brief.services == ["photography", "food"]
    assert brief.ac_preference == "ac"
    assert brief.wifi and brief.restrooms
    assert not brief.extra_rooms
    assert brief.customizations is None


def test_invalid_answers_reprompt_the_same_question():
    state, _ = intake.start()
    state, _, _ = intake.step(state, "Workshop")
    state, _, _ = intake.step(state, "Teach teams to build agents")
    state, _, _ = intake.step(state, "Pune")

    state, reply, action = intake.step(state, "lots of people")

    assert action == "continue"
    assert reply.startswith("I need a number of people")
    assert "attendees" not in state["slots"]
    assert "How many attendees" in reply


def test_decor_budget_cannot_exceed_total_budget():
    state, _, _ = run(ANSWERS[:5])  # up to the total budget
    state, reply, action = intake.step(state, "80000")

    assert action == "continue"
    assert "Decor cannot cost more than the total budget" in reply
    assert "decor_budget" not in state["slots"]


def test_skipping_optional_questions_stores_defaults():
    state, _, _ = run(ANSWERS[:5])
    state, _, _ = intake.step(state, "skip")  # decor
    state, _, _ = intake.step(state, "2 days")  # schedule
    state, _, _ = intake.step(state, "none")  # services
    state, _, _ = intake.step(state, "none")  # filters
    state, reply, action = intake.step(state, "skip")  # customizations

    assert action == "ready"
    assert state["slots"]["decor_budget"] == 0.0
    assert state["slots"]["services"] == []
    assert state["slots"]["filters"]["ac_preference"] == "either"
    brief = intake.to_brief(state["slots"])
    assert brief.customizations is None
    assert brief.duration_hours == 16  # 2 days at the default 8 hours a day


def test_schedule_parsing_variants():
    assert intake.parse_schedule("8") == {"days": 1, "hours_per_day": 8.0}
    assert intake.parse_schedule("3 days") == {"days": 3, "hours_per_day": 8.0}
    assert intake.parse_schedule("1 day, 6 hours") == {"days": 1, "hours_per_day": 6.0}
    assert intake.parse_schedule("no idea") is None


def test_filter_parsing_distinguishes_ac_from_non_ac():
    assert intake.parse_filters("non-AC please")["ac_preference"] == "non_ac"
    assert intake.parse_filters("we need AC")["ac_preference"] == "ac"
    assert intake.parse_filters("wifi")["ac_preference"] == "either"
    assert intake.parse_filters("Wi-Fi and extra rooms")["wifi"] is True
    assert intake.parse_filters("Wi-Fi and extra rooms")["extra_rooms"] is True


def test_yes_confirms_only_when_ready():
    state, _, _ = run(ANSWERS[:3])
    _, _, action = intake.step(state, "yes")
    assert action == "continue"  # still collecting, so "yes" is treated as an answer and rejected

    state, _, _ = run(ANSWERS)
    _, _, action = intake.step(state, "yes")
    assert action == "confirm"


def test_change_reopens_an_answer_and_returns_to_ready():
    state, _, _ = run(ANSWERS)

    state, reply, action = intake.step(state, "change budget")
    assert action == "continue"
    assert "total budget" in reply
    assert not intake.is_ready(state)

    state, reply, action = intake.step(state, "60000")
    assert action == "ready"
    assert state["slots"]["budget"] == 60_000


def test_absorb_fills_only_empty_slots():
    state, _, _ = run(ANSWERS[:4])  # event, goal, location, attendees
    filled = intake.absorb(state, {"attendees": 300, "budget": 40_000, "location": "Pune", "unknown": 1})

    assert filled == ["budget"]
    assert state["slots"]["attendees"] == 200  # existing answers are not overwritten
    assert state["slots"]["budget"] == 40_000


def test_describe_lists_collected_and_missing_in_order():
    state, _, _ = run(ANSWERS[:3])
    view = intake.describe(state)

    assert [item["label"] for item in view["collected"]] == ["Event", "Goal", "Location"]
    assert view["missing"][0] == "Attendees"
    assert view["ready"] is False


def test_every_quick_reply_option_is_accepted_by_the_parser():
    """Clicking any suggested option must be understood, not bounced back as invalid."""
    for slot, spec in intake.OPTIONS.items():
        for choice in spec["choices"]:
            value, hint = intake.PARSERS[slot](choice, {"budget": 10**9})
            assert hint is None, f"{slot}: option {choice!r} rejected"


def test_multi_select_services_and_filters_are_combined_into_one_answer():
    state, _, _ = run(ANSWERS[:7])  # up to schedule; next question is services (multi)
    options = intake.current_options(state)
    assert options["mode"] == "multi"

    state, _, _ = intake.step(state, "Photography, Food")
    state, _, _ = intake.step(state, "AC, Wi-Fi")
    assert state["slots"]["services"] == ["photography", "food"]
    assert state["slots"]["filters"]["wifi"] is True


def test_options_follow_the_question_being_asked():
    state, _ = intake.start()
    assert intake.current_options(state)["choices"][0]["label"] == "Workshop"
    state, _, _ = intake.step(state, "Workshop")
    state, _, _ = intake.step(state, "Teach teams to build agents")
    state, _, _ = intake.step(state, "Pune")
    assert intake.current_options(state)["choices"][0]["label"] == "50"
    assert intake.describe(state)["options"] is not None


def test_no_options_once_ready():
    state, _, _ = run(ANSWERS)
    assert intake.current_options(state) is None


def test_budget_accepts_lakh_and_crore_in_rupees():
    assert intake.PARSERS["budget"]("5 lakh", {})[0] == 500_000
    assert intake.PARSERS["budget"]("1.5 crore", {})[0] == 15_000_000
    assert intake.PARSERS["budget"]("50k", {})[0] == 50_000


def test_money_options_are_shown_as_rupee_amounts():
    state, _, _ = run(ANSWERS[:4])  # up to the budget question
    labels = [choice["label"] for choice in intake.current_options(state)["choices"]]
    assert labels[:2] == ["₹10,000", "₹50,000"]


def test_attendees_is_a_stepper_and_budget_is_a_slider_in_rupees():
    state, _, _ = run(ANSWERS[:3])
    attendees = intake.current_options(state)
    assert attendees["mode"] == "stepper" and attendees["min"] == 1 and attendees["max"] == 100_000

    state, _, _ = intake.step(state, "200")
    budget = intake.current_options(state)
    assert budget["mode"] == "slider"
    assert budget["min"] == 10_000 and budget["max"] == 1_000_000 and budget["step"] == 5_000


def test_progress_is_the_share_of_details_collected():
    state, _ = intake.start()
    assert intake.progress(state) == 0
    state, _, _ = run(ANSWERS[:5])
    assert intake.progress(state) == 50


def test_offline_extraction_reads_a_free_text_prompt():
    values = intake.extract_offline("A one-day AI workshop for 150 people in Pune")
    assert values["event_type"] == "AI workshop"
    assert values["attendees"] == 150
    assert values["schedule"] == {"days": 1, "hours_per_day": 8.0}
    assert values["location"] == "Pune"


def test_offline_extraction_reads_budget_in_lakh():
    values = intake.extract_offline("College fest for 500 students with budget 5 lakh")
    assert values["event_type"] == "College fest"
    assert values["attendees"] == 500
    assert values["budget"] == 500_000


def test_offline_extraction_leaves_unclear_text_alone():
    assert intake.extract_offline("Pune") == {}
