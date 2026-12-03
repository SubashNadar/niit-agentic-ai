"""@pytest.mark.db: GET /api/v1/papers[/{paper_id}] against the seeded corpus.

Requires `docker compose up -d postgres`, `uv run alembic upgrade head`, and either a
prior `uv run python scripts/seed_dev_data.py` or lets this test seed it (idempotent).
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


def test_list_papers_returns_all_seeded_papers(client: TestClient) -> None:
    response = client.get("/api/v1/papers", params={"page_size": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 6


def test_filter_by_year_returns_only_matching_papers(client: TestClient) -> None:
    response = client.get("/api/v1/papers", params={"year": 2022})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"].startswith("FlashAttention")


def test_filter_by_keyword(client: TestClient) -> None:
    response = client.get("/api/v1/papers", params={"keyword": "flash attention"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert any("FlashAttention" in item["title"] for item in body["items"])


def test_get_paper_detail_includes_authors_and_citations(client: TestClient) -> None:
    # paper_id 2 = "Attention Is All You Need" (2nd insert in seed_dev_data.py)
    response = client.get("/api/v1/papers/2")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Attention Is All You Need"
    assert len(body["authors"]) == 2
    assert len(body["citing_papers"]) == 5  # papers 1, 3, 4, 5, 6 cite it


def test_get_paper_detail_404_for_missing_paper(client: TestClient) -> None:
    response = client.get("/api/v1/papers/999999")
    assert response.status_code == 404


def test_get_paper_detail_omits_external_metadata_when_mcp_unconfigured(
    client: TestClient,
) -> None:
    # No MCP_SERVER_URL in the test environment, so app/services/integrations/
    # mcp_client.py must never attempt a real network call here.
    response = client.get("/api/v1/papers/2")
    assert response.status_code == 200
    assert response.json()["external_metadata"] is None


def test_get_paper_detail_includes_external_metadata_when_mcp_configured(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.routers.papers.fetch_external_paper_metadata",
        lambda paper, settings: {
            "semantic_scholar_id": "649def34f8be52c8b66281af98ae884c09aef38",
            "citation_count": 123456,
            "reference_count": 42,
            "url": "https://www.semanticscholar.org/paper/649def34",
        },
    )

    response = client.get("/api/v1/papers/2")

    assert response.status_code == 200
    external = response.json()["external_metadata"]
    assert external["source"] == "semantic_scholar"
    assert external["citation_count"] == 123456
