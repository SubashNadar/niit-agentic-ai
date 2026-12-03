"""Numeric-fidelity guardrail (STRATEGY.md §5.8): every number in a claim (accuracy %,
dataset size, parameter count) must string/fuzzy-match a number present in the cited
source chunk. Catches the common LLM failure mode of "rounding" or misremembering
statistics — since MVP claims are derived directly from source-chunk sentences (see
synthesizer.py), this mostly guards against a future generation path that free-composes
claims instead of quoting chunks directly.
"""

import re

from app.schemas.guardrail import GuardrailResult
from app.services.generation.synthesizer import CitationDraft

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def check_numeric_fidelity(citations: list[CitationDraft]) -> GuardrailResult:
    mismatches = []
    for citation in citations:
        claim_numbers = set(_NUMBER_RE.findall(citation.claim))
        if not claim_numbers:
            continue
        source_numbers = set(_NUMBER_RE.findall(citation.source_text))
        missing = claim_numbers - source_numbers
        if missing:
            mismatches.append((citation.node_id, missing))

    if mismatches:
        detail = "; ".join(
            f"{node_id}: numbers {nums} not found in source" for node_id, nums in mismatches
        )
        return GuardrailResult(name="numeric_fidelity", passed=False, detail=detail)
    return GuardrailResult(name="numeric_fidelity", passed=True)
