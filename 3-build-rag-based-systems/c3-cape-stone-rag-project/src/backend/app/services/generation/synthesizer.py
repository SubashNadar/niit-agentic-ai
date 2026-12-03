"""Builds the {answer, citations[]} pair from retrieved chunks + generated text.

STRATEGY.md §5.6 (closed-context system constraint) requires structured output with a
`citations: [{claim, node_id}]` field per factual sentence rather than free-text
citations. For the MVP, each citation's claim is derived directly from its source
chunk's own text (the first sentence) rather than asking the LLM to self-report which
chunk backs which sentence — this keeps citation_grounding (guardrails/citation_grounding.py)
meaningful even in the offline-stub generation path, where there is no real LLM output
to parse citations out of.
"""

import re
from dataclasses import dataclass

from app.config import Settings
from app.db.models.chunk import Chunk
from app.services.generation.llm_client import generate_tokens

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass
class CitationDraft:
    claim: str
    node_id: str
    paper_id: int
    source_text: str  # the chunk content this claim was drawn from, for grounding checks


def _first_sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    parts = _SENTENCE_SPLIT_RE.split(text)
    return parts[0].strip()


def build_citation_drafts(chunks: list[Chunk], max_citations: int = 5) -> list[CitationDraft]:
    drafts = []
    for chunk in chunks[:max_citations]:
        claim = _first_sentence(chunk.content)
        if not claim:
            continue
        drafts.append(
            CitationDraft(
                claim=claim,
                node_id=str(chunk.chunk_id),
                paper_id=chunk.paper_id,
                source_text=chunk.content,
            )
        )
    return drafts


def synthesize_full_answer(
    query: str,
    chunks: list[Chunk],
    settings: Settings,
    skill_instructions: list[str] | None = None,
) -> str:
    """Consume the token generator to completion — used by the non-streaming
    POST /api/v1/query endpoint. The streaming endpoint instead consumes
    generate_tokens() incrementally itself (see services/streaming/stream_query.py).
    """
    context_texts = [c.content for c in chunks]
    return "".join(generate_tokens(query, context_texts, settings, skill_instructions))
