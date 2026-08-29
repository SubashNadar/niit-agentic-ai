"""Stage 1 of query routing (STRATEGY.md §4): cheap deterministic regex pre-check for
obvious SQL-only patterns. Short-circuits straight to SQL, skipping the LLM call
entirely — both for cost/latency and so the system behaves identically whether or not an
API key is configured for these queries.
"""

import re

from pydantic import BaseModel, Field


class RoutingEntities(BaseModel):
    papers: list[str] = Field(default_factory=list)
    authors: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)


class RoutingDecision(BaseModel):
    route: str  # "RAG" | "SQL" | "HYBRID" | "CLARIFY"
    confidence: float
    entities: RoutingEntities = Field(default_factory=RoutingEntities)
    reasoning: str = ""


# Obvious metadata-lookup patterns — deliberately conservative: a false SQL match on a
# conceptual question is worse than occasionally falling through to Stage 2.
_SQL_PATTERNS = [
    re.compile(r"\bhow many papers?\b", re.IGNORECASE),
    re.compile(r"\blist all authors? of\b", re.IGNORECASE),
    re.compile(r"\bwhat venue was\b.*\bpublished\b", re.IGNORECASE),
    re.compile(r"\bcitation count for\b", re.IGNORECASE),
    re.compile(r"\bhow many citations?\b", re.IGNORECASE),
    re.compile(r"\bwho (?:wrote|authored)\b", re.IGNORECASE),
    re.compile(r"\bwhat year was\b.*\bpublished\b", re.IGNORECASE),
    re.compile(r"\blist (?:all )?papers? (?:by|from)\b", re.IGNORECASE),
]

_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


def match_sql_heuristic(query: str) -> RoutingDecision | None:
    """Return a high-confidence SQL RoutingDecision if `query` matches an obvious
    metadata-lookup pattern, else None (caller falls through to Stage 2).
    """
    for pattern in _SQL_PATTERNS:
        if pattern.search(query):
            years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", query)]
            return RoutingDecision(
                route="SQL",
                confidence=0.95,
                entities=RoutingEntities(years=years),
                reasoning=f"Stage 1 regex match: '{pattern.pattern}'",
            )
    return None
