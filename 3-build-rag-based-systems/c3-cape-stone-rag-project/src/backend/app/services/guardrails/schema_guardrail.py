"""Output-schema guardrail (STRATEGY.md §5.10).

The plan called for `guardrails-ai`, but it carries native build dependencies that are
prone to fail cleanly on Windows dev machines (and in minimal CI containers) — not worth
blocking the MVP pass on. Plain Pydantic validation gives the same guarantee for this
use case (a fixed, fully-typed response schema, not free-form LLM-authored JSON that
needs a retry/repair loop): `app/schemas/query.py`'s `QueryResponse` model already
enforces every field's type and required-ness. This function exists as the guardrail
pipeline's schema-validation stage so it's a first-class, auditable step alongside the
other guardrails, not a validation that's implicit and invisible.
"""

from pydantic import ValidationError

from app.schemas.guardrail import GuardrailResult
from app.schemas.query import QueryResponse


def validate_response_schema(candidate: dict) -> GuardrailResult:
    try:
        QueryResponse.model_validate(candidate)
    except ValidationError as exc:
        return GuardrailResult(name="schema", passed=False, detail=str(exc))
    return GuardrailResult(name="schema", passed=True)
