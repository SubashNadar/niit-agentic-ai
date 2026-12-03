"""Jira issue creation on escalation — mirrors notifications.py's Slack webhook and
mcp_client.py's external-API shape: a real, optional, offline-safe integration, not a
Phase-2 stub. A second STRATEGY.md §7 handoff channel alongside Slack, not a replacement
for it — both run independently off the same `Escalation` row.

Talks directly to the Jira Cloud REST API (`POST {base_url}/rest/api/3/issue`) with HTTP
Basic Auth (account email + API token — Jira Cloud's documented scheme for personal API
tokens, https://id.atlassian.com/manage-profile/security/api-tokens), not an MCP server
or OAuth app.

Optional like every other external integration in this app: unset `JIRA_BASE_URL` (or any
of `JIRA_EMAIL`/`JIRA_API_TOKEN`/`JIRA_PROJECT_KEY`) means escalations are still created
and queryable via the API, just without a Jira ticket filed. A delivery failure (network
error, bad credentials, Jira outage) is logged and swallowed, never raised — same contract
as `notify_escalation`: a broken Jira integration must not turn into a 500 for the user
whose query triggered the escalation.
"""

from __future__ import annotations

import logging

import httpx

from app.config import Settings
from app.db.models.escalation import Escalation

logger = logging.getLogger(__name__)


def _description_adf(escalation: Escalation) -> dict:
    """Jira Cloud's v3 issue API takes the description as Atlassian Document Format
    (ADF), not plain text or markdown — a `doc` node containing one `paragraph` per line.
    """
    route = escalation.routing_trace.get("route", "unknown")
    confidence = escalation.routing_trace.get("confidence")
    confidence_text = f"{confidence:.2f}" if isinstance(confidence, int | float) else "n/a"
    guardrails = ", ".join(escalation.failed_guardrails) or "none listed"
    question = (
        escalation.conversation[-1]["content"] if escalation.conversation else "(no query recorded)"
    )

    lines = [
        f"Escalation ID: {escalation.escalation_id}",
        f"Route: {route} (confidence {confidence_text})",
        f"Failed guardrails: {guardrails}",
        f"Question: {question}",
    ]
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": line}]} for line in lines
        ],
    }


def create_jira_issue(escalation: Escalation, settings: Settings) -> dict | None:
    """Best-effort Jira ticket for a newly created escalation. No-op when
    `settings.has_jira` is False; never raises on delivery failure. Returns the created
    issue's response body (`key`, `id`, `self`) on success, `None` otherwise.
    """
    if not settings.has_jira:
        logger.debug(
            "Escalation %s created; Jira integration unconfigured, skipping issue creation.",
            escalation.escalation_id,
        )
        return None

    payload = {
        "fields": {
            "project": {"key": settings.jira_project_key},
            "summary": f"ResearchHub escalation {escalation.escalation_id}",
            "issuetype": {"name": settings.jira_issue_type},
            "description": _description_adf(escalation),
        }
    }

    try:
        response = httpx.post(
            f"{settings.jira_base_url.rstrip('/')}/rest/api/3/issue",
            json=payload,
            auth=(settings.jira_email, settings.jira_api_token),
            timeout=settings.jira_timeout_seconds,
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError:
        logger.warning(
            "Failed to create Jira issue for escalation %s.",
            escalation.escalation_id,
            exc_info=True,
        )
        return None
