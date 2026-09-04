"""Escalation notification — STRATEGY.md §7: "optionally notify via email or Slack
webhook... don't let a packet silently rot in `pending`."

A plain Slack Incoming Webhook POST, not an MCP tool call: MCP itself remains the
Phase-2 stub in app/services/integrations/mcp_client.py (no MCP server is deployed
anywhere in this repo's infra). This module is the smaller, self-contained half of
STRATEGY.md §7's two named integration targets — it needs no third-party server and no
new trust surface, just one outbound HTTPS POST to a URL the operator configures.

Optional like every other external integration in this app: unset
`SLACK_ESCALATION_WEBHOOK_URL` means escalations are still created and queryable via the
API, just without a push notification. A delivery failure (network error, bad webhook
URL, Slack outage) is logged and swallowed, never raised — a reviewer not getting pinged
must not turn into a 500 for the user whose query triggered the escalation.
"""

from __future__ import annotations

import logging

import httpx

from app.config import Settings
from app.db.models.escalation import Escalation

logger = logging.getLogger(__name__)


def _format_message(escalation: Escalation) -> dict:
    route = escalation.routing_trace.get("route", "unknown")
    confidence = escalation.routing_trace.get("confidence")
    confidence_text = f"{confidence:.2f}" if isinstance(confidence, int | float) else "n/a"
    guardrails = ", ".join(escalation.failed_guardrails) or "none listed"
    question = escalation.conversation[-1]["content"] if escalation.conversation else "(no query recorded)"

    text = (
        ":rotating_light: *New ResearchHub escalation* "
        f"(`{escalation.escalation_id}`)\n"
        f"*Route:* {route} (confidence {confidence_text})\n"
        f"*Failed guardrails:* {guardrails}\n"
        f"*Question:* {question}"
    )
    return {"text": text}


def notify_escalation(escalation: Escalation, settings: Settings) -> None:
    """Best-effort push notification for a newly created escalation. No-op when
    `settings.has_slack_notifications` is False; never raises on delivery failure.
    """
    if not settings.has_slack_notifications:
        logger.debug(
            "Escalation %s created; SLACK_ESCALATION_WEBHOOK_URL unset, skipping notification.",
            escalation.escalation_id,
        )
        return

    try:
        response = httpx.post(
            settings.slack_escalation_webhook_url,
            json=_format_message(escalation),
            timeout=settings.notification_timeout_seconds,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        logger.warning(
            "Failed to deliver Slack notification for escalation %s.",
            escalation.escalation_id,
            exc_info=True,
        )
