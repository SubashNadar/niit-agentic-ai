"""Shared shapes for the guardrail pipeline (app/services/guardrails/).

Each guardrail returns a `GuardrailResult` — pass/fail plus enough detail to build the
escalation handoff packet (STRATEGY.md §7) if the pipeline decides to escalate.
"""

from pydantic import BaseModel


class GuardrailResult(BaseModel):
    name: str
    passed: bool
    detail: str = ""


class PipelineResult(BaseModel):
    """Aggregate result of running every guardrail over one generated answer."""

    results: list[GuardrailResult]
    escalate: bool
    final_confidence: float

    @property
    def failed_guardrails(self) -> list[str]:
        return [r.name for r in self.results if not r.passed]
