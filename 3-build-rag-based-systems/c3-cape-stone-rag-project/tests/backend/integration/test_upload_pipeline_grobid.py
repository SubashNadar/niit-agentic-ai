"""@pytest.mark.db: GROBID wired into the upload pipeline as the primary parser
(STRATEGY.md §1), with an automatic fallback to the existing PyMuPDF/pdfplumber path on
any GROBID failure. Calls `process_upload` directly (not through the HTTP API) so each
test can hand it a distinct `Settings(grobid_url=...)` without fighting the
`get_settings()` lru_cache singleton the FastAPI app itself uses.
"""

import httpx
import pymupdf as fitz
import pytest

from app.config import Settings
from app.db.models.chunk import SectionType
from app.db.models.paper import Author, Paper, PaperAuthor, UploadStatus
from app.services.ingestion.upload_pipeline import process_upload

pytestmark = pytest.mark.db

# These tests create real, non-session-scoped Paper rows (uploads normally do carry
# owner_session_id/expires_at, but process_upload itself doesn't care) directly in the
# shared dev database used by test_papers_sql_routes.py / the eval harness, which assert
# exact counts against the seeded 6-paper corpus — every paper created here must be
# deleted again, or those unrelated tests start failing on stray extra rows.

_DOCUMENT = {
    "title": "Efficient Attention Mechanisms",
    "authors": [{"name": "Ada Researcher", "affiliation": "Test University"}],
    "venue": "Journal of Testing",
    "year": 2023,
    "abstract": "This paper studies efficient attention mechanisms for transformers.",
    "sections": [
        {
            "section_id": "s1",
            "title": "Introduction",
            "order": 1,
            "content": "This is the introduction section with enough content to form a chunk.",
        },
        {
            "section_id": "s2",
            "title": "Methods",
            "order": 2,
            "content": "This is the methods section describing the approach taken here.",
        },
    ],
    "references": [],
}


def _make_pdf(tmp_path, name: str, sentence: str) -> str:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), sentence)
    path = str(tmp_path / name)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def processing_paper_id(db_session):
    """A fresh `Paper` row in `processing` state. `process_upload` opens its own
    session and commits independently of `db_session`'s rollback-on-teardown, so this
    fixture deletes the row (DB-level `ondelete=CASCADE` takes its chunks/paper_authors
    with it) and the "Ada Researcher" test author explicitly on teardown, rather than
    relying on `db_session`'s rollback to undo anything.
    """
    paper = Paper(title="placeholder.pdf", upload_status=UploadStatus.processing)
    db_session.add(paper)
    db_session.commit()
    db_session.refresh(paper)
    paper_id = paper.paper_id

    yield paper_id

    db_session.query(Paper).filter(Paper.paper_id == paper_id).delete(synchronize_session=False)
    db_session.query(Author).filter(Author.name == "Ada Researcher").delete(
        synchronize_session=False
    )
    db_session.commit()


def test_grobid_success_populates_metadata_and_section_tagged_chunks(
    db_session, processing_paper_id, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "app.services.ingestion.upload_pipeline.parse_pdf_via_grobid",
        lambda pdf_path, settings: _DOCUMENT,
    )
    paper_id = processing_paper_id
    pdf_path = _make_pdf(tmp_path, "paper.pdf", "placeholder content")

    process_upload(paper_id, pdf_path, Settings(grobid_url="http://fake-grobid:8070"))

    db_session.expire_all()
    updated = db_session.get(Paper, paper_id)
    assert updated.upload_status == UploadStatus.ready
    assert updated.title == "Efficient Attention Mechanisms"
    assert updated.publication_venue == "Journal of Testing"
    assert updated.publication_year == 2023
    assert updated.abstract.startswith("This paper studies")

    authors = (
        db_session.query(Author)
        .join(PaperAuthor, PaperAuthor.author_id == Author.author_id)
        .filter(PaperAuthor.paper_id == paper_id)
        .all()
    )
    assert any(a.name == "Ada Researcher" for a in authors)

    section_titles = {c.section_title for c in updated.chunks}
    assert {"Introduction", "Methods"} <= section_titles
    intro_chunk = next(c for c in updated.chunks if c.section_title == "Introduction")
    assert intro_chunk.section_type == SectionType.intro


def test_grobid_failure_falls_back_to_pymupdf_pdfplumber(
    db_session, processing_paper_id, tmp_path, monkeypatch
):
    def raise_connect_error(pdf_path, settings):
        raise httpx.ConnectError("boom", request=httpx.Request("POST", "http://fake-grobid"))

    monkeypatch.setattr(
        "app.services.ingestion.upload_pipeline.parse_pdf_via_grobid", raise_connect_error
    )
    paper_id = processing_paper_id
    sentence = "Fallback content sentence for the upload pipeline test."
    pdf_path = _make_pdf(tmp_path, "fallback.pdf", sentence)

    process_upload(paper_id, pdf_path, Settings(grobid_url="http://fake-grobid:8070"))

    db_session.expire_all()
    updated = db_session.get(Paper, paper_id)
    assert updated.upload_status == UploadStatus.ready
    assert updated.title == sentence
    assert all(c.section_title is None for c in updated.chunks)


def test_grobid_unconfigured_skips_straight_to_fallback(
    db_session, processing_paper_id, tmp_path, monkeypatch
):
    def fail_if_called(pdf_path, settings):
        raise AssertionError("parse_pdf_via_grobid should not be called when unconfigured")

    monkeypatch.setattr(
        "app.services.ingestion.upload_pipeline.parse_pdf_via_grobid", fail_if_called
    )
    paper_id = processing_paper_id
    sentence = "No GROBID configured for this upload."
    pdf_path = _make_pdf(tmp_path, "no-grobid.pdf", sentence)

    process_upload(paper_id, pdf_path, Settings())

    db_session.expire_all()
    updated = db_session.get(Paper, paper_id)
    assert updated.upload_status == UploadStatus.ready
    assert updated.title == sentence
