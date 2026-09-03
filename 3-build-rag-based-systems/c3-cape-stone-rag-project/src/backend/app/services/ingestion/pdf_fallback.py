"""Real for specs/002-user-paper-upload: PyMuPDF per-page text extraction and
pdfplumber per-page table extraction for user-uploaded PDFs.

Per that spec's research.md item 1, this is the *only* PDF parsing path for uploads —
GROBID (app/services/ingestion/grobid_client.py) stays an untouched, unwired Phase-2
stub. No figure/image extraction: nothing downstream (chunking.py) uses it, so it's out
of scope here rather than built and left unused. A PDF with no extractable text layer
(a scanned image) is deliberately not OCR'd — callers detect that case (empty text across
every page) and report it as a clean failure, per the spec's edge cases.
"""

import pdfplumber
import pymupdf as fitz  # PyMuPDF's modern import name; `fitz` alias kept for readability


def extract_text_and_images(pdf_path: str) -> dict:
    """Per-page text extraction. Returns
    `{"pages": [{"page_number": int, "text": str}, ...]}`. A page with no selectable
    text (e.g. a scanned page) simply has `text == ""` — callers decide what that means
    (see this module's docstring); this function never raises for that case, only for a
    genuinely unreadable/corrupt file.
    """
    pages = []
    with fitz.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            pages.append({"page_number": page_number, "text": page.get_text().strip()})
    return {"pages": pages}


def extract_tables(pdf_path: str) -> list[dict]:
    """Per-page table extraction. Returns a list of
    `{"page_number": int, "table_index": int, "rows": list[list[str | None]]}`, one
    entry per table pdfplumber finds with clean borders/whitespace alignment. A PDF with
    no detectable tables simply yields an empty list — not an error.
    """
    tables: list[dict] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            for table_index, rows in enumerate(page.extract_tables(), start=1):
                if not rows:
                    continue
                tables.append(
                    {"page_number": page_number, "table_index": table_index, "rows": rows}
                )
    return tables
