"""Phase-2 stub. Real implementation deferred — see docs/architecture/STRATEGY.md §1.

GROBID (self-hosted via Docker, `lfoppiano/grobid`, gated behind the `ingestion` compose
profile in docker-compose.yml) is the primary structural PDF parser: title, authors,
affiliations, abstract, venue/date, section tree, and parsed bibliography with in-text
citation markers linked to bibliography entries. This module is intentionally not wired
into any router — the MVP corpus is the seeded 6-paper sample data
(docs/requirements/sample_database_schema.sql), loaded via scripts/seed_dev_data.py, not
live PDF ingestion.
"""


def parse_pdf_via_grobid(pdf_path: str) -> dict:
    """Send `pdf_path` to a running GROBID instance and return the unified document
    schema described in STRATEGY.md §1 (title, authors, sections, tables, figures,
    references). Not implemented in the MVP.
    """
    raise NotImplementedError(
        "GROBID ingestion is a Phase-2 capability. See docs/architecture/STRATEGY.md §1 "
        "for the pipeline design (GROBID -> PyMuPDF/pdfplumber fallback -> unified "
        "document schema). The MVP corpus is loaded via scripts/seed_dev_data.py instead."
    )
