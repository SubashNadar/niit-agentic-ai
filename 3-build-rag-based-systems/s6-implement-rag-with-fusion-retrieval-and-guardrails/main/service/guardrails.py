from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

import time

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InputDecision:
    allowed: bool
    reason: Optional[str] = None


@dataclass(frozen=True)
class OutputDecision:
    blocked: bool
    reason: Optional[str]
    sanitized_text: str
    pii_detected: bool
    pii_summaries: List[str]
    output_sanitized: bool


class GuardrailsValidator:
    """Guardrails using Guardrails Hub DetectPII validator for PII detection and redaction."""

    def __init__(self) -> None:
        self._pii_guard = None

        try:
            from guardrails import Guard
            from guardrails.hub import DetectPII

            self._pii_guard = Guard().use(
                DetectPII(
                    pii_entities=[
                        "EMAIL_ADDRESS",
                        "PHONE_NUMBER",
                        "US_SSN",
                        "CREDIT_CARD",
                        "US_PASSPORT",
                        "US_DRIVER_LICENSE",
                        "PERSON",
                        "LOCATION",
                        "DATE_TIME",
                    ],
                    on_fail="fix",
                )
            )
        except Exception:
            logger.exception("guardrails.init failed, PII guard disabled")
            self._pii_guard = None

    def decide_input(self, text: str) -> InputDecision:
        if not text or not text.strip():
            return InputDecision(allowed=False, reason="Empty query")

        return InputDecision(allowed=True, reason=None)

    def validate_and_sanitize_output(self, text: str) -> OutputDecision:
        pii_summaries: List[str] = []
        pii_detected: bool = False
        output_sanitized: bool = False
        sanitized: str = text

        if self._pii_guard is not None:
            try:
                result = self._pii_guard.validate(sanitized)
                candidate = result.validated_output if getattr(result, "validated_output", None) else sanitized

                if candidate != sanitized:
                    pii_detected = True
                    output_sanitized = True
                    pii_summaries.append("PII detected and redacted (DetectPII/Presidio)")

                sanitized = candidate
            except Exception:
                logger.exception("guardrails.output_validation failed, keeping original text")

        return OutputDecision(
            blocked=False,
            reason=None,
            sanitized_text=sanitized,
            pii_detected=pii_detected,
            pii_summaries=pii_summaries,
            output_sanitized=output_sanitized,
        )
