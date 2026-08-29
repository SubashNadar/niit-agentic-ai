"""Phase-2 stub. Real implementation deferred — see docs/architecture/STRATEGY.md §2.

Hierarchical GROBID-section-based chunking (LlamaIndex `HierarchicalNodeParser` +
`AutoMergingRetriever`: retrieval matches the small child chunk, generation gets the
full parent section) producing TextChunk/TableNode/FigureNode/AbstractNode rows with
citation-aware `cited_ref_ids` metadata. The MVP only ever inserts flat `ABSTRACT`
Chunk rows (scripts/seed_dev_data.py) — the `parent_chunk_id` self-FK on
app/db/models/chunk.py already exists for this, but nothing populates it yet.
"""

from app.db.models.chunk import Chunk


def chunk_document(unified_document: dict) -> list[Chunk]:
    """Split a unified document schema (STRATEGY.md §1's parsed-PDF shape) into
    hierarchical parent/child Chunk rows per the rules in STRATEGY.md §2 (one chunk per
    section, 300-500 token sub-chunks with ~15% overlap at paragraph boundaries when a
    section exceeds ~600 tokens). Not implemented in the MVP.
    """
    raise NotImplementedError(
        "Hierarchical section-based chunking is a Phase-2 capability. See "
        "docs/architecture/STRATEGY.md §2 for the chunking rules and node types."
    )
