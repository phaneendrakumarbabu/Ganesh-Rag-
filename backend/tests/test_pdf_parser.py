from pathlib import Path
import pytest
from app.ingestion.pdf_parser import PDFParser, NeedsOCRError, PDFParseError


PAPERS_DIR = Path(__file__).parent / "fixtures/papers"


def test_parse_paper_001():
    pdf_path = PAPERS_DIR / "paper_001.pdf"
    parser = PDFParser()
    metadata, chunks = parser.parse_pdf(pdf_path, collection_id="test_col", paper_id="paper_001.pdf")

    # Verify metadata
    assert "Dense Retrieval Limitations" in metadata["title"]
    assert any("Alice Chen" in a for a in metadata["authors"])
    assert metadata["year"] == 2024
    assert metadata["total_pages"] == 2

    # Verify chunks
    assert len(chunks) >= 4
    sections = {c.section for c in chunks}
    assert "Abstract" in sections
    assert "Introduction" in sections
    assert "Related Work" in sections
    assert "Methodology" in sections
    assert "References" in sections

    # Verify page numbers present on all chunks
    for chunk in chunks:
        assert chunk.page_number is not None
        assert chunk.page_number in (1, 2)
        assert chunk.source_type == "research_paper"
        assert chunk.paper_id == "paper_001.pdf"

    # Verify reference flagging
    ref_chunks = [c for c in chunks if c.section == "References"]
    assert len(ref_chunks) > 0
    for r in ref_chunks:
        assert r.symbol_type == "references"


def test_parse_paper_002():
    pdf_path = PAPERS_DIR / "paper_002.pdf"
    parser = PDFParser()
    metadata, chunks = parser.parse_pdf(pdf_path, collection_id="test_col", paper_id="paper_002.pdf")

    assert "AST-Aware Hybrid Retrieval" in metadata["title"]
    assert any("Carol Davis" in a for a in metadata["authors"])
    assert metadata["total_pages"] == 2

    sections = {c.section for c in chunks}
    assert "Abstract" in sections
    assert "Introduction" in sections
    assert "Method" in sections
    assert "Experiments" in sections
    assert "References" in sections


def test_needs_ocr_path():
    pdf_path = PAPERS_DIR / "needs_ocr.pdf"
    parser = PDFParser()
    with pytest.raises(NeedsOCRError, match="OCR is required"):
        parser.parse_pdf(pdf_path, collection_id="test_col", paper_id="needs_ocr.pdf")


def test_max_pages_limit():
    pdf_path = PAPERS_DIR / "paper_001.pdf"
    # Cap limit to 1 page when doc has 2 pages
    parser = PDFParser(max_pages=1)
    with pytest.raises(PDFParseError, match="exceeds allowed maximum"):
        parser.parse_pdf(pdf_path, collection_id="test_col")
