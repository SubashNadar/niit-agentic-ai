"""Phase-2 stub. Real implementation deferred — see docs/architecture/STRATEGY.md §1.

PyMuPDF (`fitz`) fallback text/image extraction (used when GROBID fails on
scanned/malformed PDFs, and always for pulling raster figure images) and pdfplumber
table extraction. Neither `pymupdf` nor `pdfplumber` is an MVP dependency (see
constitution.md's technology & scope constraints) — this module documents the intended
signature without importing either library, so `uv sync` never needs them installed to
run the MVP.
"""


def extract_text_and_images(pdf_path: str) -> dict:
    """PyMuPDF fallback extraction: flat text + all figure images with page number and
    bounding box. Not implemented in the MVP.
    """
    raise NotImplementedError(
        "PyMuPDF fallback extraction is a Phase-2 capability. See "
        "docs/architecture/STRATEGY.md §1 (item 2) for when this path is used (GROBID "
        "failure on scanned/malformed PDFs) and what it must produce."
    )


def extract_tables(pdf_path: str) -> list[dict]:
    """pdfplumber table extraction as structured rows/columns, with a documented
    fallback to a cropped table image + caption when extraction confidence is low. Not
    implemented in the MVP.
    """
    raise NotImplementedError(
        "pdfplumber table extraction is a Phase-2 capability. See "
        "docs/architecture/STRATEGY.md §1 (item 3) for the confidence-based fallback to "
        "a cropped image + caption instead of garbage structured data."
    )
