"""DB-free: real flat paragraph-window chunking (specs/002-user-paper-upload) against
synthetic pdf_fallback-shaped input.
"""

from app.db.models.chunk import NodeType
from app.services.ingestion.chunking import chunk_document


def _page(number: int, text: str) -> dict:
    return {"page_number": number, "text": text}


def _short_paragraph(n: int) -> str:
    return " ".join(f"word{n}_{i}" for i in range(20))  # ~20 words


def test_short_document_becomes_one_text_chunk():
    pages = [_page(1, "A short paper about self-attention.\n\nIt has two paragraphs.")]
    chunks = chunk_document(pages, tables=[])
    assert len(chunks) == 1
    assert chunks[0].node_type == NodeType.TEXT
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 1
    assert "self-attention" in chunks[0].content


def test_long_document_splits_into_multiple_windows():
    # 20 paragraphs of ~20 words each = ~400 words, comfortably over the 300-word
    # minimum window size -- must split into more than one TEXT chunk.
    paragraphs = "\n\n".join(_short_paragraph(i) for i in range(40))
    pages = [_page(1, paragraphs)]
    chunks = chunk_document(pages, tables=[])
    text_chunks = [c for c in chunks if c.node_type == NodeType.TEXT]
    assert len(text_chunks) > 1
    for chunk in text_chunks:
        assert chunk.content.strip()


def test_never_splits_a_paragraph_mid_sentence():
    paragraph = "This sentence must never be split in the middle of itself."
    pages = [_page(1, paragraph)]
    chunks = chunk_document(pages, tables=[])
    assert any(paragraph in c.content for c in chunks)


def test_consecutive_windows_overlap():
    paragraphs = "\n\n".join(_short_paragraph(i) for i in range(40))
    pages = [_page(1, paragraphs)]
    chunks = chunk_document(pages, tables=[])
    text_chunks = [c for c in chunks if c.node_type == NodeType.TEXT]
    assert len(text_chunks) >= 2
    # The last paragraph of window N is carried forward as the first paragraph of
    # window N+1, so window N's tail must reappear in window N+1's content.
    tail_of_first_window = text_chunks[0].content[-30:]
    assert tail_of_first_window in text_chunks[1].content


def test_page_range_tracks_multi_page_windows():
    pages = [_page(1, "First page content here."), _page(2, "Second page content here.")]
    chunks = chunk_document(pages, tables=[])
    text_chunks = [c for c in chunks if c.node_type == NodeType.TEXT]
    assert text_chunks[0].page_start == 1
    assert text_chunks[0].page_end == 2


def test_blank_pages_produce_no_text_chunks():
    pages = [_page(1, ""), _page(2, "")]
    chunks = chunk_document(pages, tables=[])
    assert chunks == []


def test_table_becomes_a_table_chunk():
    pages = [_page(1, "Some prose.")]
    tables = [
        {
            "page_number": 1,
            "table_index": 1,
            "rows": [["Model", "Accuracy"], ["BERT", "91.2"]],
        }
    ]
    chunks = chunk_document(pages, tables)
    table_chunks = [c for c in chunks if c.node_type == NodeType.TABLE]
    assert len(table_chunks) == 1
    assert "Model" in table_chunks[0].content
    assert "91.2" in table_chunks[0].content
    assert table_chunks[0].page_start == 1


def test_empty_table_rows_are_skipped():
    pages = [_page(1, "Some prose.")]
    tables = [{"page_number": 1, "table_index": 1, "rows": [[None, None], [None, None]]}]
    chunks = chunk_document(pages, tables)
    assert not any(c.node_type == NodeType.TABLE for c in chunks)


def test_chunks_have_no_paper_id_or_embedding_set():
    pages = [_page(1, "Some prose about a paper.")]
    chunks = chunk_document(pages, tables=[])
    assert chunks[0].paper_id is None
    assert chunks[0].embedding is None
