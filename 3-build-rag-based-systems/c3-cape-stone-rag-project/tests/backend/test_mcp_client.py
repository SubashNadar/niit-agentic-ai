"""DB-free tests for the Semantic Scholar-backed MCP client integration."""

import httpx
import pytest

from app.config import Settings
from app.db.models.paper import Paper
from app.services.integrations.mcp_client import call_mcp_tool, fetch_external_paper_metadata


def _paper(**overrides) -> Paper:
    defaults = dict(paper_id=1, title="Attention Is All You Need", doi=None, arxiv_id=None)
    defaults.update(overrides)
    return Paper(**defaults)


def _settings(**overrides) -> Settings:
    defaults = dict(mcp_server_url="https://api.semanticscholar.org/graph/v1")
    defaults.update(overrides)
    return Settings(**defaults)


class FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=None, response=self)

    def json(self) -> dict:
        return self._payload


def test_call_mcp_tool_raises_when_not_configured() -> None:
    with pytest.raises(RuntimeError):
        call_mcp_tool("lookup_paper", {"external_id": "DOI:10.1/x"}, Settings(mcp_server_url=None))


def test_call_mcp_tool_raises_for_unknown_tool() -> None:
    with pytest.raises(ValueError):
        call_mcp_tool("not_a_real_tool", {}, _settings())


def test_call_mcp_tool_lookup_paper_hits_expected_url(monkeypatch) -> None:
    calls = []

    def fake_get(url, params, headers, timeout):
        calls.append((url, params, headers, timeout))
        return FakeResponse({"paperId": "abc123", "citationCount": 42})

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    result = call_mcp_tool(
        "lookup_paper", {"external_id": "DOI:10.48550/arXiv.1706.03762"}, _settings(mcp_api_key="key")
    )

    assert result["citationCount"] == 42
    url, params, headers, timeout = calls[0]
    assert url == "https://api.semanticscholar.org/graph/v1/paper/DOI:10.48550/arXiv.1706.03762"
    assert "citationCount" in params["fields"]
    assert headers == {"x-api-key": "key"}
    assert timeout == 5.0


def test_fetch_external_paper_metadata_returns_none_when_unconfigured() -> None:
    assert fetch_external_paper_metadata(_paper(doi="10.1/x"), Settings(mcp_server_url=None)) is None


def test_fetch_external_paper_metadata_returns_none_without_identifiers() -> None:
    assert fetch_external_paper_metadata(_paper(), _settings()) is None


def test_fetch_external_paper_metadata_tries_doi_first_when_it_succeeds(monkeypatch) -> None:
    seen_ids = []

    def fake_get(url, params, headers, timeout):
        seen_ids.append(url.rsplit("/paper/", 1)[1])
        return FakeResponse({"paperId": "s2-1", "citationCount": 10, "referenceCount": 5, "url": "u"})

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    metadata = fetch_external_paper_metadata(_paper(doi="10.1/x", arxiv_id="1706.03762"), _settings())

    # DOI succeeded on the first try, so arXiv is never attempted.
    assert seen_ids == ["DOI:10.1/x"]
    assert metadata == {
        "semantic_scholar_id": "s2-1",
        "citation_count": 10,
        "reference_count": 5,
        "url": "u",
    }


def test_fetch_external_paper_metadata_falls_back_to_arxiv_when_no_doi(monkeypatch) -> None:
    seen_ids = []

    def fake_get(url, params, headers, timeout):
        seen_ids.append(url.rsplit("/paper/", 1)[1])
        return FakeResponse({"paperId": "s2-2"})

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    fetch_external_paper_metadata(_paper(arxiv_id="1706.03762"), _settings())

    assert seen_ids == ["ARXIV:1706.03762"]


def test_fetch_external_paper_metadata_falls_back_to_arxiv_when_doi_lookup_fails(
    monkeypatch,
) -> None:
    # Regression test: this repo's seeded corpus gives every paper a synthetic
    # placeholder DOI alongside a real arXiv ID (docs/requirements/sample_database_schema.sql)
    # — a DOI-only lookup would 404 and never try the identifier that actually resolves.
    seen_ids = []

    def fake_get(url, params, headers, timeout):
        external_id = url.rsplit("/paper/", 1)[1]
        seen_ids.append(external_id)
        if external_id.startswith("DOI:"):
            return FakeResponse({}, status_code=404)
        return FakeResponse({"paperId": "s2-3", "citationCount": 191243})

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    metadata = fetch_external_paper_metadata(
        _paper(doi="10.5555/nips2017.7181", arxiv_id="1706.03762"), _settings()
    )

    assert seen_ids == ["DOI:10.5555/nips2017.7181", "ARXIV:1706.03762"]
    assert metadata["semantic_scholar_id"] == "s2-3"


def test_fetch_external_paper_metadata_strips_pre_existing_arxiv_prefix(monkeypatch) -> None:
    # Regression test: this repo's seeded corpus stores arxiv_id already prefixed
    # ("arXiv:1706.03762", not "1706.03762") — must not become "ARXIV:arXiv:1706.03762".
    seen_ids = []

    def fake_get(url, params, headers, timeout):
        seen_ids.append(url.rsplit("/paper/", 1)[1])
        return FakeResponse({"paperId": "s2-4"})

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    fetch_external_paper_metadata(_paper(arxiv_id="arXiv:1706.03762"), _settings())

    assert seen_ids == ["ARXIV:1706.03762"]


def test_fetch_external_paper_metadata_swallows_http_errors(monkeypatch) -> None:
    def broken_get(url, params, headers, timeout):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", broken_get)

    result = fetch_external_paper_metadata(_paper(doi="10.1/x"), _settings())

    assert result is None


def test_fetch_external_paper_metadata_swallows_malformed_response(monkeypatch) -> None:
    def fake_get(url, params, headers, timeout):
        return FakeResponse({}, status_code=404)

    monkeypatch.setattr("app.services.integrations.mcp_client.httpx.get", fake_get)

    result = fetch_external_paper_metadata(_paper(doi="10.1/x"), _settings())

    assert result is None
