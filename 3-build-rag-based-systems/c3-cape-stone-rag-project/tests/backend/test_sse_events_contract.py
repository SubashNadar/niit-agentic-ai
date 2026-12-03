"""DB-free, load-bearing: locks the exact SSE event names and field keys from
STRATEGY.md §6 so app/services/streaming/events.py, a future showcase Artifact, and the
real backend can never silently diverge. If this test needs to change, the SSE contract
itself is changing — that's a breaking-change decision per constitution.md Principle III,
not a routine edit.
"""

import json

from app.schemas.guardrail import GuardrailResult
from app.services.streaming.events import (
    CitationVerifiedEvent,
    DoneEvent,
    GuardrailFlagEvent,
    RetrievalStartedEvent,
    RoutingDecisionEvent,
    SourceItem,
    SourcesRetrievedEvent,
    TokenEvent,
    to_sse_line,
)

EXPECTED_EVENT_FIELDS = {
    "routing_decision": {"route", "confidence"},
    "retrieval_started": {"candidate_papers"},
    "sources_retrieved": {"sources"},
    "token": {"text"},
    "citation_verified": {"claim", "node_id", "status"},
    "guardrail_flag": {"claim", "status"},
    "done": {"final_confidence", "answer_mode", "context_tokens", "guardrails"},
}


def _parse(sse_line: str) -> tuple[str, dict]:
    lines = sse_line.strip("\n").split("\n")
    assert lines[0].startswith("event: ")
    assert lines[1].startswith("data: ")
    event = lines[0][len("event: ") :]
    data = json.loads(lines[1][len("data: ") :])
    return event, data


def test_to_sse_line_format() -> None:
    line = to_sse_line(
        "done", DoneEvent(final_confidence=0.9, answer_mode="fallback", context_tokens=42)
    )
    assert line == (
        'event: done\ndata: {"final_confidence":0.9,"answer_mode":"fallback",'
        '"context_tokens":42,"guardrails":[]}\n\n'
    )


def test_routing_decision_event_fields() -> None:
    payload = RoutingDecisionEvent(route="HYBRID", confidence=0.82)
    event, data = _parse(to_sse_line("routing_decision", payload))
    assert event == "routing_decision"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["routing_decision"]


def test_retrieval_started_event_fields() -> None:
    payload = RetrievalStartedEvent(candidate_papers=14)
    event, data = _parse(to_sse_line("retrieval_started", payload))
    assert event == "retrieval_started"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["retrieval_started"]


def test_sources_retrieved_event_fields() -> None:
    payload = SourcesRetrievedEvent(sources=[SourceItem(paper_id=1, title="X", score=0.9)])
    event, data = _parse(to_sse_line("sources_retrieved", payload))
    assert event == "sources_retrieved"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["sources_retrieved"]
    assert set(data["sources"][0].keys()) == {"paper_id", "title", "score"}


def test_token_event_fields() -> None:
    event, data = _parse(to_sse_line("token", TokenEvent(text="Recent work on...")))
    assert event == "token"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["token"]


def test_citation_verified_event_fields() -> None:
    payload = CitationVerifiedEvent(claim="claim text", node_id="n1", status="confirmed")
    event, data = _parse(to_sse_line("citation_verified", payload))
    assert event == "citation_verified"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["citation_verified"]


def test_guardrail_flag_event_fields() -> None:
    payload = GuardrailFlagEvent(claim="claim text", status="unverified")
    event, data = _parse(to_sse_line("guardrail_flag", payload))
    assert event == "guardrail_flag"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["guardrail_flag"]


def test_done_event_fields() -> None:
    event, data = _parse(
        to_sse_line(
            "done", DoneEvent(final_confidence=0.91, answer_mode="full_ai", context_tokens=128)
        )
    )
    assert event == "done"
    assert set(data.keys()) == EXPECTED_EVENT_FIELDS["done"]
    assert data["guardrails"] == []


def test_done_event_guardrails_field_shape() -> None:
    payload = DoneEvent(
        final_confidence=0.75,
        answer_mode="full_ai",
        context_tokens=128,
        guardrails=[
            GuardrailResult(name="citation_grounding", passed=True, detail="0/2 unverified")
        ],
    )
    event, data = _parse(to_sse_line("done", payload))
    assert event == "done"
    assert set(data["guardrails"][0].keys()) == {"name", "passed", "detail", "behavior"}


def test_full_event_name_set_matches_strategy_contract() -> None:
    assert set(EXPECTED_EVENT_FIELDS.keys()) == {
        "routing_decision",
        "retrieval_started",
        "sources_retrieved",
        "token",
        "citation_verified",
        "guardrail_flag",
        "done",
    }
