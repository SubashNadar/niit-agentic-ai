"""Real for STRATEGY.md §1's structural PDF parser: GROBID (self-hosted via Docker,
`lfoppiano/grobid`, gated behind the `ingestion` compose profile in docker-compose.yml)
turns a PDF into TEI XML with title/authors/affiliations/venue/date, a section tree, and
an abstract — the structure a flat PyMuPDF text blob loses entirely.

Optional and offline-safe like every other external integration in this app
(`settings.has_grobid` gates it, same pattern as `has_model_reranker`/
`has_slack_notifications`): unset `GROBID_URL` means callers never invoke this module at
all and the upload pipeline (`upload_pipeline.py`) uses its existing PyMuPDF/pdfplumber
path unconditionally. When configured, a network error, non-2xx response, unparseable
TEI, or a response with no usable title/sections all surface as one of the exceptions
documented on `parse_pdf_via_grobid` below — the caller catches those and falls back to
the same PyMuPDF/pdfplumber path, mirroring `reranker.rerank_chunks`'s
model-then-offline-fallback shape.

Not built here (still Phase 2, tracked in GAP_ANALYSIS.md): equations (Nougat), raster
figure extraction (PyMuPDF already owns image extraction and GROBID doesn't produce
images anyway), and persisting the parsed bibliography into a `Citation`/entity-resolved
`Author` graph for *cited* works (the returned `references` list is the raw parsed data;
nothing downstream consumes it yet). `consolidateHeader`/`consolidateCitations` are left
off (`"0"`) to avoid GROBID reaching out to CrossRef on our behalf — this module's only
network dependency is the self-hosted GROBID instance itself.
"""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET

import httpx

from app.config import Settings

_TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}
_YEAR_RE = re.compile(r"\d{4}")


def _text(el: ET.Element | None) -> str:
    return "".join(el.itertext()).strip() if el is not None else ""


def _parse_authors(root: ET.Element) -> list[dict]:
    authors = []
    for author_el in root.findall(".//tei:sourceDesc//tei:author", _TEI_NS):
        pers = author_el.find("tei:persName", _TEI_NS)
        if pers is None:
            continue
        forename = " ".join(
            _text(f) for f in pers.findall("tei:forename", _TEI_NS) if _text(f)
        )
        surname = _text(pers.find("tei:surname", _TEI_NS))
        name = " ".join(part for part in (forename, surname) if part).strip()
        if not name:
            continue
        affiliation = _text(author_el.find(".//tei:affiliation//tei:orgName", _TEI_NS))
        authors.append({"name": name, "affiliation": affiliation or None})
    return authors


def _parse_references(root: ET.Element) -> list[dict]:
    references = []
    for index, bibl in enumerate(
        root.findall(".//tei:text/tei:back//tei:listBibl/tei:biblStruct", _TEI_NS), start=1
    ):
        title = _text(bibl.find(".//tei:analytic/tei:title", _TEI_NS)) or _text(
            bibl.find(".//tei:monogr/tei:title", _TEI_NS)
        )
        if not title:
            continue
        venue = _text(bibl.find(".//tei:monogr/tei:title", _TEI_NS))
        year = _year_from_date_element(bibl.find(".//tei:imprint/tei:date", _TEI_NS))
        references.append(
            {
                "ref_id": bibl.get("{http://www.w3.org/XML/1998/namespace}id") or f"r{index}",
                "authors": [a["name"] for a in _parse_authors(bibl)],
                "title": title,
                "venue": venue or None,
                "year": year,
            }
        )
    return references


def _extract_year(text: str) -> int | None:
    match = _YEAR_RE.search(text)
    return int(match.group()) if match else None


def _year_from_date_element(date_el: ET.Element | None) -> int | None:
    """GROBID puts the actual date in the `when` attribute (e.g.
    `<date type="published" when="2023-06-01"/>`) far more often than in element text,
    which is frequently empty on a self-closing tag — check both.
    """
    if date_el is None:
        return None
    return _extract_year(f"{date_el.get('when', '')} {_text(date_el)}")


def _parse_sections(root: ET.Element) -> list[dict]:
    sections = []
    for index, div in enumerate(root.findall(".//tei:text/tei:body/tei:div", _TEI_NS), start=1):
        head = _text(div.find("tei:head", _TEI_NS))
        paragraphs = [_text(p) for p in div.findall("tei:p", _TEI_NS)]
        content = "\n\n".join(p for p in paragraphs if p)
        if not content:
            continue
        sections.append(
            {"section_id": f"s{index}", "title": head or None, "order": index, "content": content}
        )
    return sections


def _parse_tei(xml_text: str) -> dict:
    """Raises `xml.etree.ElementTree.ParseError` on malformed XML and `ValueError` when
    GROBID returned a well-formed but unusable document (no title and no body text —
    e.g. a scanned PDF GROBID couldn't OCR either).
    """
    root = ET.fromstring(xml_text)
    title = _text(root.find(".//tei:teiHeader//tei:titleStmt/tei:title", _TEI_NS)) or _text(
        root.find(".//tei:sourceDesc//tei:analytic/tei:title", _TEI_NS)
    )
    abstract = " ".join(
        _text(p) for p in root.findall(".//tei:profileDesc/tei:abstract//tei:p", _TEI_NS)
    ).strip()
    venue = _text(root.find(".//tei:sourceDesc//tei:monogr/tei:title", _TEI_NS))
    year = _year_from_date_element(
        root.find(".//tei:sourceDesc//tei:monogr/tei:imprint/tei:date", _TEI_NS)
    )
    sections = _parse_sections(root)

    if not title and not sections:
        raise ValueError("GROBID returned no usable title or body sections")

    return {
        "title": title or None,
        "authors": _parse_authors(root),
        "venue": venue or None,
        "year": year,
        "abstract": abstract or None,
        "sections": sections,
        "references": _parse_references(root),
    }


def parse_pdf_via_grobid(pdf_path: str, settings: Settings) -> dict:
    """Send `pdf_path` to a running GROBID instance (`settings.grobid_url`, required —
    callers must check `settings.has_grobid` first) and return the unified document
    schema from STRATEGY.md §1: `title`, `authors`, `venue`, `year`, `abstract`,
    `sections` (ordered list of `{section_id, title, order, content}`), `references`.

    Raises `httpx.HTTPError` (network failure or non-2xx status), `ET.ParseError`
    (malformed TEI), or `ValueError` (well-formed TEI with no usable content) — callers
    (`upload_pipeline.process_upload`) catch all three and fall back to
    PyMuPDF/pdfplumber, per STRATEGY.md §1's parser pipeline order.
    """
    with open(pdf_path, "rb") as pdf_file:
        response = httpx.post(
            f"{settings.grobid_url.rstrip('/')}/api/processFulltextDocument",
            files={"input": (os.path.basename(pdf_path), pdf_file, "application/pdf")},
            data={"consolidateHeader": "0", "consolidateCitations": "0"},
            timeout=settings.grobid_timeout_seconds,
        )
    response.raise_for_status()
    return _parse_tei(response.text)
