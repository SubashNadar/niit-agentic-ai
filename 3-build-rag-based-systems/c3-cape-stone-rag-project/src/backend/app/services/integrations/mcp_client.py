"""Real, offline-safe external academic API integration — STRATEGY.md §7's second named
MCP use case ("external academic API lookups"); the other one, escalation notification,
is the separate app/services/integrations/notifications.py (a plain Slack webhook, not
this module — see that file's docstring for why).

Talks directly to the Semantic Scholar Graph API
(https://api.semanticscholar.org/graph/v1) rather than a real Model Context Protocol
server: no MCP server is deployed anywhere in this repo's infra, and Semantic Scholar's
public API needs no server of its own to stand up. `call_mcp_tool` keeps the
tool-invocation shape (`tool_name`, `arguments`) an MCP client would present, so a real
MCP-protocol transport could later sit behind the same interface without changing
callers.

`MCP_SERVER_URL` (`Settings.mcp_server_url`) is the opt-in switch, same as every other
integration in this app: unset means this module never makes a network call at all. Set
it to Semantic Scholar's base URL above to enable it; `MCP_API_KEY` is optional
(Semantic Scholar allows unauthenticated use at a lower rate limit).
"""

from __future__ import annotations

import logging

import httpx

from app.config import Settings
from app.db.models.paper import Paper

logger = logging.getLogger(__name__)

_LOOKUP_FIELDS = "title,citationCount,referenceCount,externalIds,url,venue,year"
_CITATION_FIELDS = "title,year,externalIds"


def _external_ids(paper: Paper) -> list[str]:
    """Semantic Scholar paper-id-type prefixes to try, DOI first (more universally
    resolvable) then arXiv. Both are attempted, not just the first present: this repo's
    seeded corpus (`docs/requirements/sample_database_schema.sql`) gives every paper a
    synthetic placeholder DOI (e.g. `10.5555/nips2017.7181`) alongside a *real* arXiv ID,
    so a DOI-only lookup would 404 on every seeded paper and never reach the one
    identifier that actually resolves.

    `paper.arxiv_id` is stored pre-prefixed in that same seed data (`"arXiv:1706.03762"`,
    not `"1706.03762"`) — strip any existing prefix before adding Semantic Scholar's own
    `ARXIV:` so a stored value is never double-prefixed into `"ARXIV:arXiv:..."`.
    """
    ids = []
    if paper.doi:
        ids.append(f"DOI:{paper.doi}")
    if paper.arxiv_id:
        bare_arxiv_id = paper.arxiv_id.split(":", 1)[-1]
        ids.append(f"ARXIV:{bare_arxiv_id}")
    return ids


def _headers(settings: Settings) -> dict[str, str]:
    return {"x-api-key": settings.mcp_api_key} if settings.mcp_api_key else {}


def _lookup_paper(arguments: dict, settings: Settings) -> dict:
    external_id = arguments["external_id"]
    response = httpx.get(
        f"{settings.mcp_server_url.rstrip('/')}/paper/{external_id}",
        params={"fields": _LOOKUP_FIELDS},
        headers=_headers(settings),
        timeout=settings.mcp_timeout_seconds,
    )
    response.raise_for_status()
    return response.json()


def _get_citation_graph(arguments: dict, settings: Settings) -> dict:
    external_id = arguments["external_id"]
    limit = arguments.get("limit", 20)
    response = httpx.get(
        f"{settings.mcp_server_url.rstrip('/')}/paper/{external_id}/citations",
        params={"fields": _CITATION_FIELDS, "limit": limit},
        headers=_headers(settings),
        timeout=settings.mcp_timeout_seconds,
    )
    response.raise_for_status()
    return response.json()


_TOOLS = {
    "lookup_paper": _lookup_paper,
    "get_citation_graph": _get_citation_graph,
}


def call_mcp_tool(tool_name: str, arguments: dict, settings: Settings) -> dict:
    """Invoke an MCP-shaped tool against the configured academic API
    (`settings.mcp_server_url`).

    Raises `RuntimeError` if `settings.has_mcp_academic_api` is False, `ValueError` for
    an unrecognized `tool_name`, or propagates `httpx.HTTPError` on a network/API
    failure. Callers that need offline-safe behavior instead of these exceptions should
    use `fetch_external_paper_metadata`, which wraps this and never raises.
    """
    if not settings.has_mcp_academic_api:
        raise RuntimeError("MCP_SERVER_URL is not configured.")
    try:
        handler = _TOOLS[tool_name]
    except KeyError:
        raise ValueError(f"unknown MCP tool: {tool_name}") from None
    return handler(arguments, settings)


def fetch_external_paper_metadata(paper: Paper, settings: Settings) -> dict | None:
    """Best-effort live citation-graph enrichment for GET /api/v1/papers/{paper_id}.

    Returns None — never raises — when MCP_SERVER_URL is unset, the paper has neither a
    DOI nor an arXiv ID to look up, or every identifier lookup fails (network, timeout,
    rate limit, malformed response, or a 404 for an identifier the API doesn't
    recognize — expected for this repo's synthetic seed DOIs). Tries DOI then arXiv
    (see `_external_ids`), not just the first identifier present, so a single unresolved
    identifier doesn't hide a resolvable one. The papers endpoint must keep serving the
    local corpus even when this optional enrichment can't complete.
    """
    if not settings.has_mcp_academic_api:
        return None

    for external_id in _external_ids(paper):
        try:
            result = call_mcp_tool("lookup_paper", {"external_id": external_id}, settings)
            return {
                "semantic_scholar_id": result.get("paperId"),
                "citation_count": result.get("citationCount"),
                "reference_count": result.get("referenceCount"),
                "url": result.get("url"),
            }
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            logger.warning(
                "Semantic Scholar lookup failed for paper %s (%s); trying next identifier"
                " if any.",
                paper.paper_id,
                external_id,
                exc_info=True,
            )
    return None
