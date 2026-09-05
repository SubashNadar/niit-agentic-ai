"""Citation-grounding guardrail (STRATEGY.md §5.7 — "the most important guardrail").

STRATEGY.md calls for "a lightweight entailment check (NLI model or a fast LLM-judge
call: 'does this source text support this claim?')". This module now implements that
for real: when `settings.has_azure_openai`, every citation batch is judged in a single
fast chat completion against the project's existing chat deployment (no separate NLI
model/dependency needed — Azure OpenAI is already the project's one AI resource, per
CLAUDE.md's "one resource/two deployments" stack decision). Any failure — missing
config, timeout, malformed response — falls back to the original MVP substitute:
fuzzy/substring token-overlap between the claim and its cited source chunk text. Per
constitution.md Principle II, the guardrail MUST run unconditionally on every request;
falling back to the deterministic overlap check (rather than skipping verification
outright) is what satisfies that even when the LLM-judge call is unavailable.

No `temperature` override on the completion call: newer reasoning-style chat
deployments (verified live against one during app/eval/harness.py's cross-paper
reasoning judge, which hit the identical pattern) reject any value but the model's
default (typically 1) with a 400 `unsupported_value` error — a fixed `temperature=0`,
this module's original approach, would have silently degraded this guardrail to its
offline fallback on *every* call against such a deployment, never actually running the
real judge despite `settings.has_azure_openai` being true. Slight run-to-run judgment
variance is an acceptable tradeoff for a guardrail whose failure mode is an honest
fallback, not silence.
"""

import json
import re
from difflib import SequenceMatcher

from app.config import Settings
from app.schemas.query import Citation, CitationStatus
from app.services.generation.synthesizer import CitationDraft

# Below this overlap ratio, a claim is not considered grounded in its cited source
# (offline fallback path only).
GROUNDING_OVERLAP_THRESHOLD = 0.5

_WORD_RE = re.compile(r"[a-z0-9]+")

_JUDGE_SYSTEM_PROMPT = """You are a strict fact-checking judge. You will receive a JSON \
object with a "pairs" array of {"index": int, "claim": string, "source_text": string}. \
For each pair, decide whether source_text entails/supports claim — i.e. a careful reader \
of source_text alone would agree claim is true. Do not use outside knowledge; judge only \
against the given source_text. Respond with a JSON object exactly of the shape \
{"verdicts": [{"index": int, "supported": bool}, ...]}, one entry per input pair, no \
other keys or text."""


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


def _llm_judge_verdicts(citations: list[CitationDraft], settings: Settings) -> list[bool]:
    """Ask the chat deployment, in one call, whether each claim is entailed by its
    cited source text. Raises on any transport/parsing problem — callers must catch
    and fall back rather than let a judge-call failure break the response.
    """
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    pairs = [
        {"index": i, "claim": draft.claim, "source_text": draft.source_text[:1500]}
        for i, draft in enumerate(citations)
    ]
    response = client.chat.completions.create(
        model=settings.azure_openai_chat_deployment,
        max_completion_tokens=1024,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"pairs": pairs})},
        ],
    )
    content = response.choices[0].message.content
    payload = json.loads(content)
    verdicts_by_index = {int(v["index"]): bool(v["supported"]) for v in payload["verdicts"]}
    return [verdicts_by_index[i] for i in range(len(citations))]


def _offline_grounded(draft: CitationDraft) -> bool:
    return _token_overlap_ratio(draft.claim, draft.source_text) >= GROUNDING_OVERLAP_THRESHOLD


def verify_citations(
    citations: list[CitationDraft], settings: Settings | None = None
) -> list[Citation]:
    """Verify each claim is grounded in its cited source text.

    Uses the real LLM-judge entailment check when Azure OpenAI is configured; any
    failure (missing config, timeout, malformed response) falls back to the
    deterministic token-overlap check so this guardrail always runs unconditionally.
    """
    verdicts: list[bool] | None = None
    if settings is not None and settings.has_azure_openai and citations:
        try:
            verdicts = _llm_judge_verdicts(citations, settings)
        except Exception:  # noqa: BLE001 - fall back rather than skip verification
            verdicts = None

    verified = []
    for i, draft in enumerate(citations):
        supported = verdicts[i] if verdicts is not None else _offline_grounded(draft)
        status = CitationStatus.confirmed if supported else CitationStatus.unverified
        verified.append(
            Citation(
                claim=draft.claim, node_id=draft.node_id, paper_id=draft.paper_id, status=status
            )
        )
    return verified
