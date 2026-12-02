import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pymupdf as fitz
from app.config import settings
from app.models.chunk import Chunk
from app.ingestion.paper_chunker import PaperChunker

logger = logging.getLogger("rag_assistant.pdf")

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False


class PDFParseError(Exception):
    pass


class NeedsOCRError(PDFParseError):
    """Raised when PDF lacks an extractable text layer."""
    pass


SECTION_REGEX = re.compile(
    r"^(?:\d+[\.\s]+)?(abstract|introduction|related\s+work|background|methodology|method|experiments|experimental\s+setup|results|discussion|conclusion|references)\b",
    re.IGNORECASE,
)

TABLE_FIGURE_REGEX = re.compile(
    r"^(table\s+\d+|figure\s+\d+|fig\.\s*\d+)[\s:\.]",
    re.IGNORECASE,
)

EQUATION_REGEX = re.compile(
    r"(\b(?:[a-zA-Z]\([a-zA-Z0-9_, ]+\)|[a-zA-Z]_[a-zA-Z0-9]+|\b(?:argmax|argmin|sum|prod|int|sigma|alpha|beta|gamma|lambda|theta)\b)\s*=\s*[^;\.\n]+)",
    re.IGNORECASE,
)


def _table_to_markdown(table: List[List[Optional[str]]]) -> str:
    """Format raw table grid into Markdown table."""
    if not table or len(table) < 2:
        return ""
    cleaned = [[(c or "").strip().replace("\n", " ") for c in row] for row in table]
    header = cleaned[0]
    if not any(header):
        return ""
    separator = ["---"] * len(header)
    lines = [f"| {' | '.join(header)} |", f"| {' | '.join(separator)} |"]
    for row in cleaned[1:]:
        padded = row + [""] * max(0, len(header) - len(row))
        lines.append(f"| {' | '.join(padded[:len(header)])} |")
    return "\n".join(lines)


def _latexify_equations(text: str) -> str:
    """Detect un-escaped equations and wrap them in LaTeX $...$ delimiters."""
    def replacer(match):
        eq = match.group(1).strip()
        if eq.startswith("$") and eq.endswith("$"):
            return eq
        return f"${eq}$"
    return EQUATION_REGEX.sub(replacer, text)


class PDFParser:
    def __init__(self, max_pages: int = settings.MAX_PDF_PAGES):
        self.max_pages = max_pages
        self.chunker = PaperChunker()

    def parse_pdf(
        self,
        pdf_path: Path,
        collection_id: str,
        paper_id: Optional[str] = None,
    ) -> Tuple[Dict[str, any], List[Chunk]]:
        """
        Parse scientific research paper PDF into structured metadata and semantic chunks.
        Extracts sections, Markdown tables (via pdfplumber), and LaTeX math blocks.
        """
        doc = fitz.open(str(pdf_path))
        try:
            total_pages = len(doc)
            if total_pages > self.max_pages:
                raise PDFParseError(
                    f"PDF page count exceeds allowed maximum ({total_pages} > {self.max_pages})"
                )

            # Check text layer presence across entire document
            total_text_length = sum(len(page.get_text().strip()) for page in doc)
            if total_text_length < 50:
                raise NeedsOCRError("PDF does not contain an extractable text layer. OCR is required.")

            paper_ident = paper_id or pdf_path.stem
            metadata = self._extract_metadata(doc, pdf_path)

            # Extract sections, tables, and paragraph blocks
            sections_data = self._extract_sections(doc, pdf_path)

            all_chunks: List[Chunk] = []
            for sec_name, blocks in sections_data.items():
                is_refs = "reference" in sec_name.lower()
                sec_chunks = self.chunker.chunk_section(
                    paper_id=paper_ident,
                    collection_id=collection_id,
                    title=metadata["title"],
                    authors=metadata["authors"],
                    year=metadata["year"],
                    section=sec_name,
                    text_blocks=blocks,
                    is_references=is_refs,
                )
                all_chunks.extend(sec_chunks)

            return metadata, all_chunks

        finally:
            doc.close()

    def _extract_metadata(self, doc: fitz.Document, pdf_path: Path) -> Dict[str, any]:
        meta = doc.metadata or {}
        title = meta.get("title", "").strip()
        author_str = meta.get("author", "").strip()
        authors = [a.strip() for a in re.split(r"[,;]", author_str) if a.strip()] if author_str else []
        # Check first page text for published year
        if len(doc) > 0:
            first_page_text = doc[0].get_text()
            match = re.search(r"\b(20[12]\d|199\d)\b", first_page_text)
            if match:
                year = int(match.group(1))

        if not year:
            creation_date = meta.get("creationDate", "")
            if creation_date:
                match = re.search(r"(\d{4})", creation_date)
                if match:
                    year = int(match.group(1))

        # First-page heuristic if metadata is sparse
        if len(doc) > 0 and (not title or title.lower().startswith("untitled") or not authors):
            first_page = doc[0]
            blocks = first_page.get_text("blocks")
            blocks.sort(key=lambda b: (b[1], b[0]))

            if not title and blocks:
                for b in blocks[:3]:
                    text = b[4].strip()
                    if text and len(text) > 5 and not text.lower().startswith("arxiv"):
                        title = text.replace("\n", " ")
                        break

            if not authors and len(blocks) > 1:
                cand = blocks[1][4].strip()
                if cand and len(cand) < 150 and not cand.lower().startswith("abstract"):
                    authors = [a.strip() for a in re.split(r"[,;]", cand) if a.strip()]

        title = title or pdf_path.stem.replace("_", " ").title()
        if not authors:
            authors = ["Unknown Authors"]
        if not year:
            year = 2024

        return {
            "title": title,
            "authors": authors,
            "year": year,
            "total_pages": len(doc),
            "status": "ready",
        }

    def _extract_sections(self, doc: fitz.Document, pdf_path: Path) -> Dict[str, List[dict]]:
        """Group page blocks into canonical paper sections with extracted tables and LaTeX formulas."""
        sections: Dict[str, List[dict]] = {}
        current_section = "Introduction"

        # Pre-extract tables via pdfplumber if available
        tables_by_page: Dict[int, List[str]] = {}
        if HAS_PDFPLUMBER:
            try:
                with pdfplumber.open(str(pdf_path)) as pdoc:
                    for p_idx, page in enumerate(pdoc.pages):
                        raw_tables = page.extract_tables()
                        for t in raw_tables:
                            md_table = _table_to_markdown(t)
                            if md_table:
                                tables_by_page.setdefault(p_idx + 1, []).append(md_table)
            except Exception as e:
                logger.warning(f"pdfplumber table extraction warning: {e}")

        for page_idx, page in enumerate(doc):
            page_num = page_idx + 1
            blocks = page.get_text("blocks")
            blocks.sort(key=lambda b: (b[1], b[0]))

            for b in blocks:
                text = b[4].strip()
                if not text:
                    continue

                # Detect LaTeX equations
                text_with_latex = _latexify_equations(text)

                # Check if block is a section heading
                first_line = text.split("\n")[0].strip()
                match = SECTION_REGEX.match(first_line)
                if match and len(first_line) < 60:
                    current_section = match.group(1).title()
                    rest = "\n".join(text_with_latex.split("\n")[1:]).strip()
                    if current_section not in sections:
                        sections[current_section] = []
                    if rest:
                        sections[current_section].append({
                            "text": rest,
                            "page": page_num,
                            "type": "paragraph",
                        })
                    continue

                if current_section not in sections:
                    sections[current_section] = []

                # Check if block is a table or figure caption
                blk_type = "paragraph"
                if TABLE_FIGURE_REGEX.match(first_line):
                    blk_type = "table" if "table" in first_line.lower() else "figure"

                sections[current_section].append({
                    "text": text_with_latex,
                    "page": page_num,
                    "type": blk_type,
                })

            # Append any extracted tables for this page
            if page_num in tables_by_page:
                if current_section not in sections:
                    sections[current_section] = []
                for md_tbl in tables_by_page[page_num]:
                    sections[current_section].append({
                        "text": f"TABLE:\n{md_tbl}",
                        "page": page_num,
                        "type": "table",
                    })

        return sections
