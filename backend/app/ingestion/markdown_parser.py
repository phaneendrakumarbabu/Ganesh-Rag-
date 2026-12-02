from typing import List, Optional
from markdown_it import MarkdownIt
from app.models.chunk import Chunk


class MarkdownParser:
    def __init__(self):
        self.md = MarkdownIt()

    def parse_markdown(
        self,
        raw_markdown: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        """Split markdown by heading structure while preserving code fences and line numbers."""
        lines = raw_markdown.splitlines()
        if not lines:
            return []

        tokens = self.md.parse(raw_markdown)
        chunks: List[Chunk] = []

        current_h1: Optional[str] = None
        current_h2: Optional[str] = None
        current_section_lines: List[str] = []
        section_start_line = 1

        i = 0
        total_tokens = len(tokens)

        # Track headings and their line numbers
        heading_indices: List[dict] = []
        for idx, token in enumerate(tokens):
            if token.type == "heading_open":
                level = int(token.tag[1:]) if len(token.tag) > 1 and token.tag[1:].isdigit() else 1
                inline_token = tokens[idx + 1] if idx + 1 < total_tokens else None
                title = inline_token.content if inline_token and inline_token.type == "inline" else ""
                start_l = (token.map[0] + 1) if token.map else 1
                heading_indices.append({
                    "level": level,
                    "title": title,
                    "line": start_l,
                })

        if not heading_indices:
            # No headings, chunk as single or line window
            content = "\n".join(lines)
            return [
                Chunk.create(
                    source_type="documentation",
                    collection_id=collection_id,
                    repository_id=repository_id,
                    filepath=filepath,
                    filename=filepath.split("/")[-1],
                    language="markdown",
                    start_line=1,
                    end_line=len(lines),
                    title=filepath.split("/")[-1],
                    section="Document",
                    content=content,
                )
            ]

        # Slice between consecutive headings
        for idx, h in enumerate(heading_indices):
            s_line = h["line"]
            e_line = heading_indices[idx + 1]["line"] - 1 if idx + 1 < len(heading_indices) else len(lines)
            
            section_title = h["title"]
            if h["level"] == 1:
                current_h1 = section_title
                current_h2 = None
            elif h["level"] >= 2:
                current_h2 = section_title

            section_content = "\n".join(lines[s_line - 1 : e_line])
            if section_content.strip():
                chunks.append(
                    Chunk.create(
                        source_type="documentation",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=filepath.split("/")[-1],
                        language="markdown",
                        start_line=s_line,
                        end_line=e_line,
                        title=current_h1 or filepath.split("/")[-1],
                        section=current_h1 or section_title,
                        subsection=current_h2 if current_h2 != current_h1 else None,
                        symbol_name=section_title,
                        symbol_type="heading",
                        content=section_content,
                    )
                )

        return chunks
