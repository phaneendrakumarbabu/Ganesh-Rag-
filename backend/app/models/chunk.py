import hashlib
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


SourceType = Literal["code", "documentation", "openapi", "research_paper"]


class Chunk(BaseModel):
    chunk_id: str
    source_type: SourceType
    collection_id: str
    repository_id: Optional[str] = None
    paper_id: Optional[str] = None
    filepath: Optional[str] = None
    filename: Optional[str] = None
    language: Optional[str] = None
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    page_number: Optional[int] = None
    section: Optional[str] = None
    subsection: Optional[str] = None
    symbol_name: Optional[str] = None
    symbol_type: Optional[str] = None
    title: Optional[str] = None
    authors: Optional[List[str]] = None
    year: Optional[int] = None
    source_path: Optional[str] = None
    content: str
    embed_text: str
    content_hash: str
    parse_fallback: bool = False

    @staticmethod
    def compute_content_hash(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def create(
        cls,
        source_type: SourceType,
        collection_id: str,
        content: str,
        repository_id: Optional[str] = None,
        paper_id: Optional[str] = None,
        filepath: Optional[str] = None,
        filename: Optional[str] = None,
        language: Optional[str] = None,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
        page_number: Optional[int] = None,
        section: Optional[str] = None,
        subsection: Optional[str] = None,
        symbol_name: Optional[str] = None,
        symbol_type: Optional[str] = None,
        title: Optional[str] = None,
        authors: Optional[List[str]] = None,
        year: Optional[int] = None,
        source_path: Optional[str] = None,
        parse_fallback: bool = False,
        header_override: Optional[str] = None,
    ) -> "Chunk":
        content_hash = cls.compute_content_hash(content)

        # Contextual header: path · symbol_type symbol_name OR title · section
        if header_override:
            header = header_override
        elif source_type in ("code", "openapi"):
            loc = filepath or filename or ""
            sym = f"{symbol_type} {symbol_name}".strip() if (symbol_type or symbol_name) else ""
            header = f"{loc} · {sym}".strip(" ·")
        else:
            doc_title = title or filename or paper_id or ""
            sec = section or ""
            header = f"{doc_title} · {sec}".strip(" ·")

        embed_text = f"{header}\n\n{content}".strip() if header else content

        # Stable chunk ID according to §4:
        # sha1(collection_id|filepath_or_paper|start|end|content_hash)[:16]
        path_or_paper = filepath or paper_id or filename or ""
        s = start_line if start_line is not None else ""
        e = end_line if end_line is not None else ""
        raw_key = f"{collection_id}|{path_or_paper}|{s}|{e}|{content_hash}"
        chunk_id = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:16]

        return cls(
            chunk_id=chunk_id,
            source_type=source_type,
            collection_id=collection_id,
            repository_id=repository_id,
            paper_id=paper_id,
            filepath=filepath,
            filename=filename,
            language=language,
            start_line=start_line,
            end_line=end_line,
            page_number=page_number,
            section=section,
            subsection=subsection,
            symbol_name=symbol_name,
            symbol_type=symbol_type,
            title=title,
            authors=authors,
            year=year,
            source_path=source_path,
            content=content,
            embed_text=embed_text,
            content_hash=content_hash,
            parse_fallback=parse_fallback,
        )
