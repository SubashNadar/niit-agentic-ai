"""@pytest.mark.db: POST /api/v1/query and /api/v1/query/stream against the seeded
corpus — exercises the full routing -> retrieval -> generation -> guardrail pipeline
end to end, with zero API keys (the expected grading/demo environment).
"""

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db


@pytest.fixture(scope="module", autouse=True)
def _ensure_seeded():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "backend" / "scripts"))
    from seed_dev_data import seed

    seed()


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


def test_sql_route_counts_papers_by_year(client: TestClient) -> None:
    response = client.post("/api/v1/query", json={"query": "How many papers were published in 2019?"})
    assert response.status_code == 200
    body = response.json()
    assert body["route_used"] == "SQL"
    assert "2" in body["answer"]  # Sparse Transformers + BERT


def test_sql_route_lists_flashattention_authors(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query", json={"query": "List all authors of the FlashAttention paper"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["route_used"] == "SQL"
    assert "Tri Dao" in body["answer"]


def test_sql_route_counts_papers_citing_a_title(client: TestClient) -> None:
    # Regression test: "how many papers cite <title>" must not be shadowed by the
    # more general "how many papers" substring check, which would otherwise return
    # the total corpus count (6) instead of the actual citing-paper count (5, from
    # the seeded CITATIONS list: papers 1, 3, 4, 5, 6 all cite "Attention Is All You
    # Need").
    response = client.post(
        "/api/v1/query", json={"query": "How many papers cite Attention Is All You Need?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["route_used"] == "SQL"
    assert "5 papers" in body["answer"]
    assert "cite" in body["answer"]


def test_conceptual_followup_after_sql_turn_does_not_inherit_sql_route(
    client: TestClient,
) -> None:
    # Regression test: routing must key off the current turn's query alone. A
    # SQL-flavored prior question sitting in `conversation` history used to leak
    # into the text handed to the router (via contextual_query), so Stage 1's
    # "how many citations?" regex short-circuit — meant to scan only the current
    # question — matched against the embedded prior turn instead and hijacked
    # routing for this unrelated conceptual follow-up.
    response = client.post(
        "/api/v1/query",
        json={
            "query": "Explain how flash attention improves memory efficiency.",
            "conversation": [
                {"role": "user", "content": "How many citations does BERT have?"},
                {"role": "assistant", "content": "BERT has 50000 citations."},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["route_used"] != "SQL"


def test_rag_route_returns_well_formed_response(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query", json={"query": "compare attention efficiency approaches across these papers"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["route_used"] in ("RAG", "HYBRID", "CLARIFY")
    assert isinstance(body["answer"], str) and body["answer"]
    assert isinstance(body["confidence"], float)
    for citation in body["citations"]:
        assert citation["status"] in ("confirmed", "unverified")


def test_stream_query_emits_full_ordered_event_sequence(client: TestClient) -> None:
    with client.stream(
        "POST",
        "/api/v1/query/stream",
        json={"query": "compare attention efficiency approaches across these papers"},
    ) as response:
        assert response.status_code == 200
        events_seen = []
        for line in response.iter_lines():
            if line.startswith("event: "):
                events_seen.append(line[len("event: ") :])

    assert events_seen[0] == "routing_decision"
    assert "retrieval_started" in events_seen
    assert "sources_retrieved" in events_seen
    assert "done" in events_seen
    assert events_seen[-1] == "done"
    # retrieval_started must come before sources_retrieved, which must come before done.
    assert events_seen.index("retrieval_started") < events_seen.index("sources_retrieved")
    assert events_seen.index("sources_retrieved") < events_seen.index("done")
