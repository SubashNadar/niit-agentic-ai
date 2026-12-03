"""DB-free: real PyMuPDF text extraction and pdfplumber table extraction against tiny
synthetic PDFs built on the fly (via PyMuPDF itself) rather than checked-in binary
fixtures.
"""

import pymupdf as fitz  # PyMuPDF

from app.services.ingestion.pdf_fallback import extract_tables, extract_text_and_images


def _make_text_pdf(tmp_path, text: str) -> str:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    path = str(tmp_path / "text.pdf")
    doc.save(path)
    doc.close()
    return path


def _make_blank_pdf(tmp_path) -> str:
    doc = fitz.open()
    doc.new_page()
    path = str(tmp_path / "blank.pdf")
    doc.save(path)
    doc.close()
    return path


def _make_table_pdf(tmp_path) -> str:
    """A drawn 2x2 grid (outer rect + one cross), the shape pdfplumber's default
    line-based table detection looks for.
    """
    doc = fitz.open()
    page = doc.new_page()
    x0, y0, x1, y1 = 72, 72, 372, 172
    mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
    page.draw_rect(fitz.Rect(x0, y0, x1, y1))
    page.draw_line(fitz.Point(mid_x, y0), fitz.Point(mid_x, y1))
    page.draw_line(fitz.Point(x0, mid_y), fitz.Point(x1, mid_y))
    page.insert_text((x0 + 10, y0 + 20), "Model")
    page.insert_text((mid_x + 10, y0 + 20), "Accuracy")
    page.insert_text((x0 + 10, mid_y + 20), "BERT")
    page.insert_text((mid_x + 10, mid_y + 20), "91.2")
    path = str(tmp_path / "table.pdf")
    doc.save(path)
    doc.close()
    return path


def test_extract_text_returns_page_text(tmp_path):
    path = _make_text_pdf(tmp_path, "Transformers use self-attention.")
    result = extract_text_and_images(path)
    assert len(result["pages"]) == 1
    assert "self-attention" in result["pages"][0]["text"]
    assert result["pages"][0]["page_number"] == 1


def test_extract_text_blank_page_has_no_text(tmp_path):
    """The unit-level stand-in for "scanned PDF, no text layer" — no OCR is attempted
    (research.md item 1), callers detect this by empty text across every page.
    """
    path = _make_blank_pdf(tmp_path)
    result = extract_text_and_images(path)
    assert result["pages"][0]["text"] == ""


def test_extract_tables_detects_bordered_grid(tmp_path):
    path = _make_table_pdf(tmp_path)
    tables = extract_tables(path)
    assert len(tables) == 1
    flat_cells = [cell for row in tables[0]["rows"] for cell in row if cell]
    assert any("Model" in c for c in flat_cells)
    assert any("91.2" in c for c in flat_cells)
    assert tables[0]["page_number"] == 1


def test_extract_tables_no_tables_on_plain_text(tmp_path):
    path = _make_text_pdf(tmp_path, "Just prose, no table here.")
    assert extract_tables(path) == []
