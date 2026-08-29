"""Citation-grounding guardrail (STRATEGY.md §5.7 — "the most important guardrail").

Real version (Phase 2) is a lightweight NLI/entailment model or fast LLM-judge call
answering "does this source text support this claim?" (see
app/services/ingestion for the analogous Phase-2-stub pattern; this guardrail itself
is NOT stubbed — the MVP substitute below is a deliberate, documented simplification per
the implementation plan's MVP-real vs Phase-2-stub table, not a placeholder). MVP
implementation: fuzzy/substring token-overlap between the claim and its cited source
chunk text. Since claims are extracted directly from source-chunk sentences
(synthesizer.py), overlap is near-total for MVP data and the check mainly guards against
a future generation path that free-composes claims instead of quoting chunks — exactly
the seam where a real NLI model would slot in later.
"""

import re
from difflib import SequenceMatcher

from app.schemas.query import Citation, CitationStatus
from app.services.generation.synthesizer import CitationDraft

# Below this overlap ratio, a claim is not considered grounded in its cited source.
GROUNDING_OVERLAP_THRESHOLD = 0.5

_WORD_RE = re.compile(r"[a-z0-9]+")


def _token_overlap_ratio(claim: str, source_text: str) -> float:
    claim_tokens = set(_WORD_RE.findall(claim.lower()))
    source_tokens = set(_WORD_RE.findall(source_text.lower()))
    if not claim_tokens:
        return 0.0
    overlap = len(claim_tokens & source_tokens) / len(claim_tokens)
    # Blend with a sequence-similarity ratio to also catch near-verbatim substrings that
    # token-set overlap alone can under-score (e.g. reordered short phrases).
    sequence_ratio = SequenceMatcher(None, claim.lower(), source_text.lower()).find_longest_match(
        0, len(claim), 0, len(source_text)
    ).size / max(len(claim), 1)
    return max(overlap, sequence_ratio)


def verify_citations(citations: list[CitationDraft]) -> list[Citation]:
    verified = []
    for draft in citations:
        ratio = _token_overlap_ratio(draft.claim, draft.source_text)
        status = (
            CitationStatus.confirmed
            if ratio >= GROUNDING_OVERLAP_THRESHOLD
            else CitationStatus.unverified
        )
        verified.append(
            Citation(
                claim=draft.claim, node_id=draft.node_id, paper_id=draft.paper_id, status=status
            )
        )
    return verified
