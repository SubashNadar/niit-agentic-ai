"""DB-free: chunking over a GROBID unified document schema (grobid_client.py), as
opposed to test_chunking_upload.py's flat PyMuPDF/pdfplumber path.
"""

from app.db.models.chunk import NodeType, SectionType
from app.services.ingestion.chunking import chunk_grobid_document


def _words(n: int, prefix: str = "word") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_abstract_becomes_one_abstract_chunk():
    document = {"abstract": "A short abstract.", "sections": []}
    chunks = chunk_grobid_document(document)

    assert len(chunks) == 1
    assert chunks[0].node_type == NodeType.ABSTRACT
    assert chunks[0].section_title == "Abstract"
    assert chunks[0].section_type == SectionType.abstract


def test_sections_carry_real_section_titles_and_inferred_types():
    document = {
        "abstract": None,
        "sections": [
            {"section_id": "s1", "title": "Introduction", "order": 1, "content": "Intro text."},
            {"section_id": "s2", "title": "Methods", "order": 2, "content": "Methods text."},
            {"section_id": "s3", "title": "Acknowledgements", "order": 3, "content": "Thanks."},
        ],
    }
    chunks = chunk_grobid_document(document)

    by_title = {c.section_title: c for c in chunks}
    assert by_title["Introduction"].section_type == SectionType.intro
    assert by_title["Methods"].section_type == SectionType.method
    assert by_title["Acknowledgements"].section_type is None
    assert all(c.node_type == NodeType.TEXT for c in chunks)


def test_long_section_splits_into_multiple_windows():
    document = {
        "abstract": None,
        "sections": [
            {
                "section_id": "s1",
                "title": "Results",
                "order": 1,
                "content": "\n\n".join(_words(20, f"p{i}_") for i in range(40)),
            }
        ],
    }
    chunks = chunk_grobid_document(document)

    assert len(chunks) > 1
    assert all(c.section_title == "Results" for c in chunks)
    assert all(c.section_type == SectionType.result for c in chunks)


def test_empty_sections_and_missing_abstract_produce_no_chunks():
    document = {
        "abstract": None,
        "sections": [{"section_id": "s1", "title": "Empty", "order": 1, "content": ""}],
    }
    assert chunk_grobid_document(document) == []


def test_chunks_have_no_paper_id_or_embedding_set():
    document = {"abstract": "Some abstract text.", "sections": []}
    chunks = chunk_grobid_document(document)

    assert chunks[0].paper_id is None
    assert chunks[0].embedding is None
