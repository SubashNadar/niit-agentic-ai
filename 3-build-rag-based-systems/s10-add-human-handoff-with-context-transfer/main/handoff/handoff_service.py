import os
import re
import logging
import smtplib
import datetime
import secrets
from email.mime.text import MIMEText
from typing import Dict, Any, Optional
from llama_index.core.settings import Settings


logger = logging.getLogger(__name__)

FAITHFULNESS_THRESHOLD = 0.6
RELEVANCE_THRESHOLD = 0.5
CONFIDENCE_THRESHOLD = 40

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
EMAIL_FROM = os.getenv("APPLICATION_EMAIL")
EMAIL_TO = os.getenv("SUPPORT_EMAIL")


def generate_handoff_reference_id(now: Optional[datetime.datetime] = None) -> str:
    """Generate a unique handoff reference ID in format: HO-YYYYMMDD-HHMMSS-HEXCODE"""
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    timestamp = now.strftime("%Y%m%d-%H%M%S")
    return f"HO-{timestamp}-{secrets.token_hex(3).upper()}"


def evaluate_score(
    faithfulness: Optional[float],
    relevance: Optional[float],
    user_question: str,
    no_chunks: bool
) -> Dict[str, Any]:
    """Determines if the system should escalate based on evaluation scores."""
    if no_chunks:
        return {"trigger": True, "reason": "retrieval returned no context"}

    if faithfulness is None or relevance is None:
        return {"trigger": True, "reason": "evaluation scores unavailable"}

    if faithfulness < FAITHFULNESS_THRESHOLD:
        return {"trigger": True, "reason": "faithfulness below threshold"}

    if relevance < RELEVANCE_THRESHOLD:
        return {"trigger": True, "reason": "answer relevance below threshold"}

    keywords = ("human", "agent", "support", "escalate")
    if any(keyword in user_question.lower() for keyword in keywords):
        return {"trigger": True, "reason": "explicit user request"}

    return {"trigger": False, "reason": ""}


async def evaluate_confidence_score(answer: str) -> Dict[str, Any]:
    """Evaluate LLM confidence score (0-100) and trigger handoff if below threshold (40)."""
    llm = Settings.llm
    if llm is None:
        logger.warning("Settings.llm is not configured; skipping confidence evaluation.")
        return {"trigger": False, "reason": "", "confidence": 50}

    prompt = (
        "Rate your confidence that the following answer is correct and complete, "
        "on a scale from 0 (no confidence) to 100 (full confidence).\n"
        f"Answer: {answer}\n"
        "Respond with only the numeric confidence score."
    )

    confidence = 50
    try:
        response = llm.complete(prompt)
        digits = re.findall(r"\d+", response.text)
        if digits:
            confidence = max(0, min(100, int(digits[0])))
    except Exception as e:
        logger.error(f"Confidence evaluation error: {e}", exc_info=True)
        confidence = 50

    trigger = confidence < CONFIDENCE_THRESHOLD
    reason = f"low LLM confidence score ({confidence}/100)" if trigger else ""

    return {"trigger": trigger, "reason": reason, "confidence": confidence}


async def evaluate_explicit_user_request(message: str) -> Dict[str, Any]:
    """LLM-based classifier for explicit user request or frustration."""
    llm = Settings.llm
    if llm is None:
        logger.warning("Settings.llm is not configured; skipping explicit request evaluation.")
        return {"trigger": False, "reason": ""}

    prompt = (
        "Determine whether the user is explicitly asking to talk to a human, "
        "requesting to escalate/support, or expressing strong frustration that "
        "indicates they want human assistance instead of an automated answer.\n"
        f"User message: {message}\n"
        'Respond with only "YES" or "NO".'
    )

    trigger = False
    try:
        response = llm.complete(prompt)
        trigger = "YES" in response.text.upper()
    except Exception as e:
        logger.error(f"Explicit user request evaluation error: {e}", exc_info=True)
        trigger = False

    reason = "explicit user request for human assistance" if trigger else ""

    return {"trigger": trigger, "reason": reason}


def send_handoff_email(context: Dict[str, Any]):
    """Send human handoff email via SMTP with full context."""
    if not all([SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, EMAIL_FROM, EMAIL_TO]):
        logger.warning(
            "SMTP configuration incomplete (SMTP_HOST/SMTP_USERNAME/SMTP_PASSWORD/"
            "APPLICATION_EMAIL/SUPPORT_EMAIL required); skipping handoff email."
        )
        return

    reference_id = context.get("reference_id", "N/A")
    trigger_reason = context.get("trigger_reason", "N/A")

    subject = f"[HUMAN HANDOFF] Ref {reference_id} – {trigger_reason}"

    body = "\n".join([
        f"Reference ID: {reference_id}",
        f"Trace ID: {context.get('trace_id', 'N/A')}",
        f"Timestamp: {context.get('timestamp', 'N/A')}",
        f"Priority: {context.get('priority', 'N/A')}",
        f"Trigger Reason: {trigger_reason}",
        "",
        "User Metadata:",
        f"{context.get('user_metadata', {})}",
        "",
        "Query History:",
        f"{context.get('query_history', 'N/A')}",
        "",
        "Generated Answer:",
        f"{context.get('generated_answer', 'N/A')}",
        "",
        "Evaluation Scores:",
        f"{context.get('evaluation_scores', {})}",
        "",
        "Retrieved Chunks:",
        f"{context.get('retrieved_chunks', 'N/A')}",
        "",
        "Conversation Flow:",
        f"{context.get('conversation_flow', 'N/A')}",
    ])

    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = EMAIL_FROM
        msg["To"] = EMAIL_TO

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.sendmail(EMAIL_FROM, [EMAIL_TO], msg.as_string())

        logger.info(f"Handoff email sent for reference {reference_id}")
    except Exception as e:
        logger.error(f"Failed to send handoff email: {e}", exc_info=True)
