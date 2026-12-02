import re
from typing import Dict, List, Optional, Set, Tuple
from pydantic import BaseModel
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate


# Citation regex patterns according to §8:
# [Source: {filepath}#L{s}-L{e}]
# [Source: {paper}#Page={p}]
# [Source: {paper}#Page={p}, Section={sec}]
CITATION_PATTERN = re.compile(r"\[Source:\s*([^\]]+)\]")
CODE_TAG_PATTERN = re.compile(r"^(.*?)(?:#L(\d+)-L(\d+))?$")
PAPER_TAG_PATTERN = re.compile(r"^([^#]+)#Page=(\d+)(?:,\s*Section=([^#]+))?$")


class ParsedCitation(BaseModel):
    raw_tag: str
    target: str
    is_code: bool
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    page: Optional[int] = None
    section: Optional[str] = None


class ValidationResult(BaseModel):
    is_valid: bool
    reason: Optional[str] = None
    citation: ParsedCitation


def parse_citation(raw_tag: str) -> Optional[ParsedCitation]:
    """Parse raw citation string inside [Source: ...]."""
    inner = raw_tag.strip()
    if inner.startswith("[Source:") and inner.endswith("]"):
        inner = inner[8:-1].strip()

    # Check paper citation format: paper.pdf#Page=5, Section=Methodology
    paper_match = PAPER_TAG_PATTERN.match(inner)
    if paper_match:
        paper_id = paper_match.group(1).strip()
        page = int(paper_match.group(2))
        sec = paper_match.group(3).strip() if paper_match.group(3) else None
        return ParsedCitation(
            raw_tag=raw_tag,
            target=paper_id,
            is_code=False,
            page=page,
            section=sec,
        )

    # Check code citation format: src/auth/service.py#L20-L57
    code_match = CODE_TAG_PATTERN.match(inner)
    if code_match:
        filepath = code_match.group(1).strip()
        s_line = int(code_match.group(2)) if code_match.group(2) else None
        e_line = int(code_match.group(3)) if code_match.group(3) else None
        return ParsedCitation(
            raw_tag=raw_tag,
            target=filepath,
            is_code=True,
            start_line=s_line,
            end_line=e_line,
        )

    return None


def validate_citation(
    citation: ParsedCitation,
    retrieved_chunks: List[Chunk],
) -> ValidationResult:
    """
    Validate citation against retrieved context blocks (§8):
    - Code: filepath in retrieved, start <= end, cited range is subset of retrieved chunk's [start, end].
    - Paper: paper in retrieved, page in retrieved pages, section matches when given.
    """
    if citation.is_code:
        # Check code chunk matches
        matching_chunks = [
            c for c in retrieved_chunks
            if (c.filepath == citation.target or c.filename == citation.target)
        ]
        if not matching_chunks:
            return ValidationResult(
                is_valid=False,
                reason=f"Filepath '{citation.target}' was not present in retrieved contexts.",
                citation=citation,
            )

        if citation.start_line is not None and citation.end_line is not None:
            if citation.start_line > citation.end_line:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Invalid line range: start ({citation.start_line}) > end ({citation.end_line}).",
                    citation=citation,
                )

            # Check cited range is subset of any chunk's [start, end]
            range_supported = any(
                c.start_line is not None
                and c.end_line is not None
                and c.start_line <= citation.start_line
                and citation.end_line <= c.end_line
                for c in matching_chunks
            )
            if not range_supported:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Line range #{citation.start_line}-{citation.end_line} exceeds retrieved chunk boundaries.",
                    citation=citation,
                )

        return ValidationResult(is_valid=True, citation=citation)

    else:
        # Paper check
        matching_papers = [
            c for c in retrieved_chunks
            if (c.paper_id == citation.target or c.filename == citation.target)
        ]
        if not matching_papers:
            return ValidationResult(
                is_valid=False,
                reason=f"Paper '{citation.target}' was not present in retrieved contexts.",
                citation=citation,
            )

        if citation.page is not None:
            valid_pages = {c.page_number for c in matching_papers if c.page_number is not None}
            if citation.page not in valid_pages:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Page {citation.page} was not retrieved for paper '{citation.target}'.",
                    citation=citation,
                )

        if citation.section is not None:
            valid_sections = {c.section.lower() for c in matching_papers if c.section}
            if citation.section.lower() not in valid_sections:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Section '{citation.section}' was not present in retrieved contexts.",
                    citation=citation,
                )

        return ValidationResult(is_valid=True, citation=citation)


def extract_all_citations(text: str) -> List[ParsedCitation]:
    """Find all [Source: ...] occurrences in text and parse them."""
    matches = CITATION_PATTERN.findall(text)
    citations: List[ParsedCitation] = []
    for m in matches:
        parsed = parse_citation(f"[Source: {m}]")
        if parsed:
            citations.append(parsed)
    return citations


def strip_unsupported_sentences(text: str, invalid_citations: List[ParsedCitation]) -> str:
    """
    Drop sentences containing invalid citations after repair failure (§8),
    and append a one-line notice.
    """
    if not invalid_citations:
        return text

    invalid_tags = {c.raw_tag for c in invalid_citations}
    # Split text into sentences
    sentences = re.split(r"(?<=[.!?])\s+", text)
    valid_sentences = []

    for s in sentences:
        if not any(tag in s for tag in invalid_tags):
            valid_sentences.append(s)

    cleaned = " ".join(valid_sentences).strip()
    notice = "\n\n*(Notice: Sentences lacking verified evidence in the indexed material were removed.)*"
    return f"{cleaned}{notice}" if cleaned else notice
