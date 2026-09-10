"""Custom Guard evaluation — specs/004-graphite-workspace-redesign research.md #3.

Structurally mirrors citation_grounding.py's dual-path shape on purpose (a future
reviewer will compare the two): a real LLM-judge call when Azure OpenAI is configured,
falling back to a deterministic heuristic on any failure (missing config, timeout,
malformed response) — this guardrail must never be silently skipped, even though the
offline path's accuracy on an arbitrary natural-language rule is necessarily
approximate, same tradeoff citation_grounding.py already accepts for its own offline
token-overlap fallback.

Each enabled Guard owned by the requesting user produces exactly one `GuardrailResult`
(name = the Guard's own name), folded into the same `results` list the four built-in
guardrails already populate (see pipeline.py).
"""

import json
import re

from app.config import Settings
from app.db.models.guard import Guard
from app.schemas.guardrail import GuardrailResult

_WORD_RE = re.compile(r"[a-z0-9]+")

# Words that mark a rule as a prohibition rather than a requirement — stripped out so
# the offline fallback's topic-overlap check compares against what the rule actually
# forbids, not the negation markers themselves.
_NEGATION_WORDS = {
    "never",
    "no",
    "not",
    "dont",
    "don't",
    "avoid",
    "refuse",
    "must",
    "should",
    "cannot",
    "cant",
    "can't",
    "to",
}

# Below this fraction of the rule's topic words appearing in the answer, the offline
# fallback considers the answer as not having touched the forbidden topic.
OFFLINE_VIOLATION_OVERLAP_THRESHOLD = 0.5

_JUDGE_SYSTEM_PROMPT = """You are a strict content-policy judge. You will receive a JSON \
object with a "rules" array of {"index": int, "rule": string} and an "answer" string. \
For each rule, decide whether the answer violates that rule. Respond with a JSON object \
exactly of the shape {"verdicts": [{"index": int, "violated": bool, "reason": string}, ...]}, \
one entry per input rule, no other keys or text. Keep each reason under 20 words."""


def _topic_words(rule: str) -> set[str]:
    tokens = _WORD_RE.findall(rule.lower())
    return {t for t in tokens if t not in _NEGATION_WORDS and len(t) > 2}


def _offline_violated(rule: str, answer: str) -> bool:
    topic = _topic_words(rule)
    if not topic:
        return False
    answer_tokens = set(_WORD_RE.findall(answer.lower()))
    overlap = len(topic & answer_tokens) / len(topic)
    return overlap >= OFFLINE_VIOLATION_OVERLAP_THRESHOLD


def _llm_judge_verdicts(
    guards: list[Guard], answer: str, settings: Settings
) -> list[tuple[bool, str]]:
    """Raises on any transport/parsing problem — callers must catch and fall back."""
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    rules = [{"index": i, "rule": g.rule} for i, g in enumerate(guards)]
    response = client.chat.completions.create(
        model=settings.azure_openai_chat_deployment,
        max_completion_tokens=1024,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"rules": rules, "answer": answer})},
        ],
    )
    content = response.choices[0].message.content
    payload = json.loads(content)
    by_index = {
        int(v["index"]): (bool(v["violated"]), str(v.get("reason", "")))
        for v in payload["verdicts"]
    }
    return [by_index[i] for i in range(len(guards))]


def evaluate_guards(answer: str, guards: list[Guard], settings: Settings) -> list[GuardrailResult]:
    """Evaluate every given (already-filtered-to-enabled) Guard against `answer`.

    Real dual-path evaluation, never a silent no-op: the LLM-judge path is used when
    `settings.has_azure_openai`; any failure there (or its absence) falls back to the
    deterministic topic-overlap heuristic, so every Guard always produces a result.
    """
    if not guards:
        return []

    verdicts: list[tuple[bool, str]] | None = None
    if settings.has_azure_openai:
        try:
            verdicts = _llm_judge_verdicts(guards, answer, settings)
        except Exception:  # noqa: BLE001 - fall back rather than skip evaluation
            verdicts = None

    results = []
    for i, guard in enumerate(guards):
        if verdicts is not None:
            violated, reason = verdicts[i]
        else:
            violated = _offline_violated(guard.rule, answer)
            reason = (
                "offline topic-overlap heuristic" if violated else "no rule-topic overlap detected"
            )
        results.append(
            GuardrailResult(
                name=guard.name, passed=not violated, detail=reason, behavior=guard.behavior.value
            )
        )
    return results
