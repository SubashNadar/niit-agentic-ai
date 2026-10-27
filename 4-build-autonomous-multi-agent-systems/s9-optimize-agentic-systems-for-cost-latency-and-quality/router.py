import re

COMPLEX_KEYWORDS = [
    "500",
    "error",
    "bug",
    "crash",
    "analyze",
    "failed",
    "deployment",
    "critical",
    "api",
    "exception",
    "timeout",
]

SIMPLE_KEYWORDS = [
    "billing",
    "invoice",
    "address",
    "update",
    "status",
    "account",
    "reset",
    "refund",
    "password",
]

MAX_SIMPLE_WORDS = 50

# Keywords match at the start of a word, so "errors" and "crashed" hit but "capital" does not hit "api".
_COMPLEX_PATTERN = re.compile(r"\b(?:" + "|".join(COMPLEX_KEYWORDS) + ")")
_SIMPLE_PATTERN = re.compile(r"\b(?:" + "|".join(SIMPLE_KEYWORDS) + ")")


def assess_complexity(description: str) -> str:
    """
    Classify a support ticket as "complex" or "simple" without calling an LLM.

    Rules, checked in order:
    1. Any complex keyword -> "complex"
    2. More than 50 words -> "complex"
    3. Any simple keyword -> "simple"
    4. Default -> "simple"
    """
    text = description.lower()

    if _COMPLEX_PATTERN.search(text):
        return "complex"

    if len(description.split()) > MAX_SIMPLE_WORDS:
        return "complex"

    if _SIMPLE_PATTERN.search(text):
        return "simple"

    return "simple"
