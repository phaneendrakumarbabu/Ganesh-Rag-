from typing import List, Optional
from app.models.chunk import Chunk


class PaperChunker:
    """Chunks structured paper sections into semantic paragraph chunks with overlap."""

    def __init__(self, target_chars: int = 1000, overlap_chars: int = 100):
        self.target_chars = target_chars
        self.overlap_chars = overlap_chars

    def chunk_section(
        self,
        paper_id: str,
        collection_id: str,
        title: str,
        authors: List[str],
        year: Optional[int],
        section: str,
        text_blocks: List[dict],
        is_references: bool = False,
    ) -> List[Chunk]:
        """
        Chunk text blocks within a section.
        text_blocks: [{'text': str, 'page': int, 'type': 'paragraph'|'table'|'figure'}]
        """
        chunks: List[Chunk] = []

        # Tables and figures are chunked separately
        regular_blocks = []
        for blk in text_blocks:
            blk_type = blk.get("type", "paragraph")
            if blk_type in ("table", "figure"):
                content = blk["text"].strip()
                if content:
                    chunks.append(
                        Chunk.create(
                            source_type="research_paper",
                            collection_id=collection_id,
                            paper_id=paper_id,
                            filename=paper_id,
                            page_number=blk["page"],
                            section=section,
                            symbol_name=f"{blk_type}_p{blk['page']}",
                            symbol_type=blk_type,
                            title=title,
                            authors=authors,
                            year=year,
                            content=content,
                            header_override=f"{title} · {section} ({blk_type})",
                        )
                    )
            else:
                regular_blocks.append(blk)

        if not regular_blocks:
            return chunks

        # Group regular paragraphs inside section
        current_text = ""
        current_page = regular_blocks[0]["page"]
        
        for blk in regular_blocks:
            blk_text = blk["text"].strip()
            if not blk_text:
                continue

            current_page = blk["page"]

            if len(current_text) + len(blk_text) <= self.target_chars:
                current_text = f"{current_text}\n\n{blk_text}".strip()
            else:
                if current_text:
                    sym_type = "references" if is_references else "paragraph"
                    chunks.append(
                        Chunk.create(
                            source_type="research_paper",
                            collection_id=collection_id,
                            paper_id=paper_id,
                            filename=paper_id,
                            page_number=current_page,
                            section=section,
                            symbol_name=f"{section}_p{current_page}",
                            symbol_type=sym_type,
                            title=title,
                            authors=authors,
                            year=year,
                            content=current_text,
                            header_override=f"{title} · {section}",
                        )
                    )
                    # Carry over overlap within the same section only
                    overlap = current_text[-self.overlap_chars :] if len(current_text) > self.overlap_chars else ""
                    current_text = f"{overlap}\n\n{blk_text}".strip() if overlap else blk_text
                else:
                    current_text = blk_text

        if current_text:
            sym_type = "references" if is_references else "paragraph"
            chunks.append(
                Chunk.create(
                    source_type="research_paper",
                    collection_id=collection_id,
                    paper_id=paper_id,
                    filename=paper_id,
                    page_number=current_page,
                    section=section,
                    symbol_name=f"{section}_p{current_page}",
                    symbol_type=sym_type,
                    title=title,
                    authors=authors,
                    year=year,
                    content=current_text,
                    header_override=f"{title} · {section}",
                )
            )

        return chunks
