"""Seed the dev database with the exact sample data from
docs/requirements/sample_database_schema.sql — reproduced here as SQLAlchemy inserts
against the Alembic-created schema (NOT by executing the raw .sql file, whose own
`CREATE TABLE` statements would conflict with the Alembic-managed tables).

Also inserts one `Chunk` row per paper (`node_type=ABSTRACT`) embedding the paper's
abstract. Embeddings use a real Azure OpenAI `text-embedding-3-small` deployment call
when AZURE_OPENAI_API_KEY/AZURE_OPENAI_ENDPOINT are set; otherwise
app.services.retrieval.embeddings.embed_text falls back to a deterministic
pseudo-embedding seeded from a hash of the abstract text (see that module's docstring) —
the system must remain fully runnable and testable with zero API keys configured, per
constitution.md.

Idempotent: re-running this script is a no-op if papers already exist.
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.base import SessionLocal  # noqa: E402
from app.db.models.chunk import Chunk, NodeType, SectionType  # noqa: E402
from app.db.models.paper import (  # noqa: E402
    Author,
    Citation,
    Keyword,
    Paper,
    PaperAuthor,
    PaperKeyword,
)
from app.services.retrieval.embeddings import embed_text  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PAPERS = [
    dict(
        title="Efficient Attention Mechanisms for Transformer Models: A Comparative Analysis",
        abstract=(
            "Transformer models have revolutionized natural language processing, but "
            "their quadratic computational complexity with respect to sequence length "
            "poses significant challenges for scaling. This paper presents a "
            "comprehensive analysis of four attention mechanisms designed to improve "
            "transformer efficiency: standard self-attention, sparse attention, linear "
            "attention, and flash attention."
        ),
        publication_year=2024,
        publication_venue="Conference on Neural Information Processing Systems (NeurIPS)",
        doi="10.5555/neurips2024.12345",
        arxiv_id="arXiv:2401.00001",
        citation_count=127,
        pdf_path="/data/papers/chen_et_al_2024_efficient_attention.pdf",
    ),
    dict(
        title="Attention Is All You Need",
        abstract=(
            "The dominant sequence transduction models are based on complex recurrent "
            "or convolutional neural networks that include an encoder and a decoder. "
            "The best performing models also connect the encoder and decoder through "
            "an attention mechanism. We propose a new simple network architecture, the "
            "Transformer, based solely on attention mechanisms."
        ),
        publication_year=2017,
        publication_venue="Advances in Neural Information Processing Systems",
        doi="10.5555/nips2017.7181",
        arxiv_id="arXiv:1706.03762",
        citation_count=89453,
        pdf_path="/data/papers/vaswani_et_al_2017_attention.pdf",
    ),
    dict(
        title="FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness",
        abstract=(
            "Transformers are slow and memory-hungry on long sequences, since the time "
            "and memory complexity of self-attention are quadratic in sequence length. "
            "Approximate attention methods have attempted to address this problem by "
            "trading off model quality to reduce the compute complexity, but often do "
            "not achieve wall-clock speedup."
        ),
        publication_year=2022,
        publication_venue="Advances in Neural Information Processing Systems",
        doi="10.5555/nips2022.9001",
        arxiv_id="arXiv:2205.14135",
        citation_count=2891,
        pdf_path="/data/papers/dao_et_al_2022_flashattention.pdf",
    ),
    dict(
        title="Generating Long Sequences with Sparse Transformers",
        abstract=(
            "Transformers have shown great success in modeling a variety of data "
            "modalities. However, the quadratic complexity of the attention mechanism "
            "limits their application to long sequences. We introduce sparse "
            "factorizations of the attention matrix which reduce this to O(n sqrt(n)) "
            "in time and space."
        ),
        publication_year=2019,
        publication_venue="arXiv preprint",
        doi=None,
        arxiv_id="arXiv:1904.10509",
        citation_count=1247,
        pdf_path="/data/papers/child_et_al_2019_sparse.pdf",
    ),
    dict(
        title="Transformers are RNNs: Fast Autoregressive Transformers with Linear Attention",
        abstract=(
            "Transformers achieve remarkable performance in several tasks but due to "
            "their quadratic complexity, with respect to the input sequence, they are "
            "prohibitively slow for very long sequences. We express the self-attention "
            "as a linear dot-product of kernel feature maps and make use of the "
            "associativity property of matrix products."
        ),
        publication_year=2020,
        publication_venue="International Conference on Machine Learning (ICML)",
        doi="10.5555/icml2020.5678",
        arxiv_id="arXiv:2006.16236",
        citation_count=983,
        pdf_path="/data/papers/katharopoulos_et_al_2020_linear.pdf",
    ),
    dict(
        title="BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
        abstract=(
            "We introduce a new language representation model called BERT, which "
            "stands for Bidirectional Encoder Representations from Transformers. "
            "Unlike recent language representation models, BERT is designed to "
            "pre-train deep bidirectional representations from unlabeled text by "
            "jointly conditioning on both left and right context."
        ),
        publication_year=2019,
        publication_venue=(
            "North American Chapter of the Association for Computational Linguistics (NAACL)"
        ),
        doi="10.18653/v1/N19-1423",
        arxiv_id="arXiv:1810.04805",
        citation_count=67821,
        pdf_path="/data/papers/devlin_et_al_2019_bert.pdf",
    ),
]

AUTHORS = [
    dict(
        name="Sarah Chen", affiliation="Stanford University", email="schen@stanford.edu",
        orcid="0000-0001-1234-5678", h_index=42,
    ),
    dict(
        name="Michael Rodriguez", affiliation="Stanford University",
        email="mrodriguez@stanford.edu", orcid="0000-0002-2345-6789", h_index=38,
    ),
    dict(
        name="Aisha Patel", affiliation="Stanford University", email="apatel@stanford.edu",
        orcid="0000-0003-3456-7890", h_index=35,
    ),
    dict(
        name="Ashish Vaswani", affiliation="Google Brain", email="avaswani@google.com",
        orcid="0000-0004-4567-8901", h_index=156,
    ),
    dict(
        name="Noam Shazeer", affiliation="Google Brain", email="noam@google.com",
        orcid="0000-0005-5678-9012", h_index=143,
    ),
    dict(
        name="Tri Dao", affiliation="Princeton University", email="tridao@princeton.edu",
        orcid="0000-0006-6789-0123", h_index=48,
    ),
    dict(
        name="Daniel Y. Fu", affiliation="Stanford University", email="danfu@stanford.edu",
        orcid="0000-0007-7890-1234", h_index=31,
    ),
    dict(
        name="Rewon Child", affiliation="OpenAI", email="rewon@openai.com",
        orcid="0000-0008-8901-2345", h_index=52,
    ),
    dict(
        name="Angelos Katharopoulos", affiliation="ETH Zurich",
        email="angelos.katharopoulos@inf.ethz.ch", orcid="0000-0009-9012-3456", h_index=29,
    ),
    dict(
        name="Jacob Devlin", affiliation="Google Research", email="jacobdevlin@google.com",
        orcid="0000-0010-0123-4567", h_index=128,
    ),
]

# (paper_index[1-based], author_index[1-based], author_position, is_corresponding)
PAPER_AUTHORS = [
    (1, 1, 1, True), (1, 2, 2, False), (1, 3, 3, False),
    (2, 4, 1, False), (2, 5, 2, False),
    (3, 6, 1, True), (3, 7, 2, False),
    (4, 8, 1, True),
    (5, 9, 1, True),
    (6, 10, 1, True),
]

KEYWORDS = [
    ("transformer models", "Deep Learning"),
    ("attention mechanisms", "Deep Learning"),
    ("computational efficiency", "Performance Optimization"),
    ("deep learning optimization", "Performance Optimization"),
    ("natural language processing", "NLP"),
    ("self-attention", "Deep Learning"),
    ("sparse attention", "Deep Learning"),
    ("linear attention", "Deep Learning"),
    ("flash attention", "Deep Learning"),
    ("language models", "NLP"),
    ("BERT", "NLP"),
    ("sequence modeling", "Deep Learning"),
    ("neural architecture", "Deep Learning"),
    ("GPU optimization", "Performance Optimization"),
    ("memory efficiency", "Performance Optimization"),
]

# (paper_index[1-based], keyword_index[1-based])
PAPER_KEYWORDS = [
    (1, 1), (1, 2), (1, 3), (1, 4), (1, 7), (1, 8), (1, 9),
    (2, 1), (2, 2), (2, 5), (2, 6), (2, 12), (2, 13),
    (3, 1), (3, 2), (3, 9), (3, 14), (3, 15),
    (4, 1), (4, 7), (4, 12), (4, 13),
    (5, 1), (5, 8), (5, 12), (5, 3),
    (6, 1), (6, 5), (6, 10), (6, 11),
]

# (citing_paper_index[1-based], cited_paper_index[1-based], context)
CITATIONS = [
    (
        1, 2,
        "The transformer architecture introduced by Vaswani et al. (2017) has become the "
        "foundation...",
    ),
    (1, 3, "Flash attention optimizes memory access patterns for modern hardware accelerators..."),
    (
        1, 4,
        "Sparse attention patterns reduce computation by limiting attention to specific "
        "positions...",
    ),
    (1, 5, "Linear attention mechanisms approximate attention with linear complexity..."),
    (3, 2, "Building on the original transformer architecture..."),
    (4, 2, "The attention mechanism from Vaswani et al. enables..."),
    (5, 2, "Transformers rely on the self-attention mechanism..."),
    (6, 2, "We build upon the transformer architecture..."),
]


def seed() -> None:
    settings = get_settings()
    session = SessionLocal()
    try:
        if session.execute(select(Paper.paper_id).limit(1)).first() is not None:
            logger.info("Papers already present — seed data looks already loaded, skipping.")
            return

        papers = [Paper(**data) for data in PAPERS]
        session.add_all(papers)
        session.flush()  # assign paper_ids in insertion order (1..6)

        authors = [Author(**data) for data in AUTHORS]
        session.add_all(authors)
        session.flush()  # assign author_ids in insertion order (1..10)

        for paper_idx, author_idx, position, corresponding in PAPER_AUTHORS:
            session.add(
                PaperAuthor(
                    paper_id=papers[paper_idx - 1].paper_id,
                    author_id=authors[author_idx - 1].author_id,
                    author_position=position,
                    is_corresponding=corresponding,
                )
            )

        keywords = [Keyword(keyword=k, category=c) for k, c in KEYWORDS]
        session.add_all(keywords)
        session.flush()  # assign keyword_ids in insertion order (1..15)

        for paper_idx, keyword_idx in PAPER_KEYWORDS:
            session.add(
                PaperKeyword(
                    paper_id=papers[paper_idx - 1].paper_id,
                    keyword_id=keywords[keyword_idx - 1].keyword_id,
                )
            )

        for citing_idx, cited_idx, context in CITATIONS:
            session.add(
                Citation(
                    citing_paper_id=papers[citing_idx - 1].paper_id,
                    cited_paper_id=papers[cited_idx - 1].paper_id,
                    citation_context=context,
                )
            )

        session.flush()

        if settings.has_azure_openai:
            logger.info(
                "Azure OpenAI configured — embedding abstracts via %s.",
                settings.azure_openai_embedding_deployment,
            )
        else:
            logger.info(
                "Azure OpenAI not configured — using deterministic offline fallback "
                "embeddings (see app/services/retrieval/embeddings.py)."
            )
        for paper in papers:
            embedding = embed_text(paper.abstract, settings)
            session.add(
                Chunk(
                    paper_id=paper.paper_id,
                    node_type=NodeType.ABSTRACT,
                    section_title="Abstract",
                    section_type=SectionType.abstract,
                    content=paper.abstract,
                    embedding=embedding,
                )
            )

        session.commit()
        logger.info(
            "Seeded %d papers, %d authors, %d keywords, %d citations, %d abstract chunks.",
            len(papers), len(authors), len(keywords), len(CITATIONS), len(papers),
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed()
