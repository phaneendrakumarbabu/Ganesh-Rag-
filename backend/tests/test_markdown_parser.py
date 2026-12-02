from pathlib import Path
from app.ingestion.markdown_parser import MarkdownParser


def test_markdown_heading_split_and_code_fence():
    md_path = Path(__file__).parent / "fixtures/sample_repo/README.md"
    content = md_path.read_text(encoding="utf-8")
    lines = content.splitlines()

    parser = MarkdownParser()
    chunks = parser.parse_markdown(
        raw_markdown=content,
        filepath="README.md",
        collection_id="test_col",
    )

    assert len(chunks) >= 3
    # Check that code block is inside the Architecture Overview chunk
    arch_chunk = next(c for c in chunks if "Architecture Overview" in (c.symbol_name or ""))
    assert "def example_startup():" in arch_chunk.content

    # Check line numbers valid and slice matching
    for chunk in chunks:
        assert chunk.start_line is not None
        assert chunk.end_line is not None
        assert chunk.start_line <= chunk.end_line
        expected_slice = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected_slice
