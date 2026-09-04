"""DB-free tests for GROBID TEI parsing and the HTTP client wrapper."""

import xml.etree.ElementTree as ET

import httpx
import pytest

from app.config import Settings
from app.services.ingestion.grobid_client import _parse_tei, parse_pdf_via_grobid

_TEI_XML = """<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt><title level="a" type="main">Efficient Attention Mechanisms</title></titleStmt>
      <sourceDesc>
        <biblStruct>
          <analytic>
            <author>
              <persName>
                <forename type="first">Ada</forename><surname>Researcher</surname>
              </persName>
              <affiliation><orgName type="institution">Test University</orgName></affiliation>
            </author>
            <title level="a" type="main">Efficient Attention Mechanisms</title>
          </analytic>
          <monogr>
            <title level="j">Journal of Testing</title>
            <imprint><date type="published" when="2023-06-01"/></imprint>
          </monogr>
        </biblStruct>
      </sourceDesc>
    </fileDesc>
    <profileDesc>
      <abstract><p>This paper studies efficient attention mechanisms.</p></abstract>
    </profileDesc>
  </teiHeader>
  <text>
    <body>
      <div><head>Introduction</head><p>This is the introduction paragraph text.</p></div>
      <div><head>Methods</head><p>This is the methods paragraph text.</p></div>
    </body>
    <back>
      <div>
        <listBibl>
          <biblStruct xml:id="b1">
            <analytic><title level="a">Attention Is All You Need</title></analytic>
            <monogr><title level="j">NeurIPS</title><imprint><date when="2017"/></imprint></monogr>
          </biblStruct>
        </listBibl>
      </div>
    </back>
  </text>
</TEI>"""


def test_parse_tei_extracts_metadata_and_sections():
    document = _parse_tei(_TEI_XML)

    assert document["title"] == "Efficient Attention Mechanisms"
    assert document["venue"] == "Journal of Testing"
    assert document["year"] == 2023
    assert document["abstract"] == "This paper studies efficient attention mechanisms."
    assert document["authors"] == [{"name": "Ada Researcher", "affiliation": "Test University"}]
    assert [s["title"] for s in document["sections"]] == ["Introduction", "Methods"]


def test_parse_tei_extracts_reference_year_from_when_attribute():
    document = _parse_tei(_TEI_XML)

    assert len(document["references"]) == 1
    reference = document["references"][0]
    assert reference["title"] == "Attention Is All You Need"
    assert reference["venue"] == "NeurIPS"
    assert reference["year"] == 2017


def test_parse_tei_raises_on_empty_document():
    empty = '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body/></text></TEI>'
    with pytest.raises(ValueError):
        _parse_tei(empty)


def test_parse_tei_raises_on_malformed_xml():
    with pytest.raises(ET.ParseError):
        _parse_tei("<TEI><unclosed>")


def test_parse_pdf_via_grobid_posts_file_and_parses_response(tmp_path, monkeypatch):
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")
    captured = {}

    def fake_post(url, files, data, timeout):
        captured["url"] = url
        captured["data"] = data
        captured["filename"] = files["input"][0]
        return httpx.Response(200, text=_TEI_XML, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)

    document = parse_pdf_via_grobid(str(pdf_path), Settings(grobid_url="http://localhost:8070/"))

    assert captured["url"] == "http://localhost:8070/api/processFulltextDocument"
    assert captured["data"] == {"consolidateHeader": "0", "consolidateCitations": "0"}
    assert captured["filename"] == "paper.pdf"
    assert document["title"] == "Efficient Attention Mechanisms"


def test_parse_pdf_via_grobid_raises_on_http_error(tmp_path, monkeypatch):
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    def fake_post(url, files, data, timeout):
        return httpx.Response(500, text="error", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)

    with pytest.raises(httpx.HTTPStatusError):
        parse_pdf_via_grobid(str(pdf_path), Settings(grobid_url="http://localhost:8070"))
