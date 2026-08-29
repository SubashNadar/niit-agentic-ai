"""Phase-2 stub. Real implementation deferred — see docs/architecture/STRATEGY.md §7.

A Model Context Protocol client for external academic-API integrations (e.g. fetching
live citation graphs, or notifying a reviewer Slack channel on escalation — STRATEGY.md
§7 calls MCP notification "a natural fit" for the escalation queue). `MCP_SERVER_URL` is
already a recognized (optional) setting in app/config.py so the connection target is
configurable once this lands, but nothing in the MVP calls this module.
"""


def call_mcp_tool(tool_name: str, arguments: dict) -> dict:
    """Invoke an MCP tool on the configured MCP server (`settings.mcp_server_url`) and
    return its structured result. Not implemented in the MVP.
    """
    raise NotImplementedError(
        "MCP client integration is a Phase-2 capability. See "
        "docs/architecture/STRATEGY.md §7 for the intended use (escalation "
        "notification, external academic API lookups)."
    )
