from pathlib import Path
from app.ingestion.tree_sitter_parser import TreeSitterParser


def test_tree_sitter_python_exact_slice():
    fixture_path = Path(__file__).parent / "fixtures/sample_repo/src/auth/service.py"
    source = fixture_path.read_text(encoding="utf-8")
    lines = source.splitlines()

    parser = TreeSitterParser()
    chunks = parser.parse_code(
        code=source,
        language="python",
        filepath="src/auth/service.py",
        collection_id="test_col",
    )

    assert len(chunks) > 0

    # Verification: every chunk slice == source
    for chunk in chunks:
        assert chunk.start_line is not None
        assert chunk.end_line is not None
        assert chunk.start_line <= chunk.end_line
        
        expected_slice = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected_slice, (
            f"Chunk slice mismatch for symbol {chunk.symbol_name} "
            f"({chunk.start_line}:{chunk.end_line})"
        )


def test_tree_sitter_typescript_exact_slice():
    fixture_path = Path(__file__).parent / "fixtures/sample_repo/src/api/client.ts"
    source = fixture_path.read_text(encoding="utf-8")
    lines = source.splitlines()

    parser = TreeSitterParser()
    chunks = parser.parse_code(
        code=source,
        language="typescript",
        filepath="src/api/client.ts",
        collection_id="test_col",
    )

    assert len(chunks) > 0

    for chunk in chunks:
        assert chunk.start_line is not None
        assert chunk.end_line is not None
        assert chunk.start_line <= chunk.end_line

        expected_slice = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected_slice


def test_tree_sitter_javascript_exact_slice():
    fixture_path = Path(__file__).parent / "fixtures/sample_repo/src/utils/helpers.js"
    source = fixture_path.read_text(encoding="utf-8")
    lines = source.splitlines()

    parser = TreeSitterParser()
    chunks = parser.parse_code(
        code=source,
        language="javascript",
        filepath="src/utils/helpers.js",
        collection_id="test_col",
    )

    assert len(chunks) >= 2

    for chunk in chunks:
        expected_slice = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected_slice


def test_tree_sitter_fallback_on_unsupported_or_syntax_error():
    broken_code = "def syntax_error_func(:\n    pass\n\n123 broken %%"
    lines = broken_code.splitlines()

    parser = TreeSitterParser()
    chunks = parser.parse_code(
        code=broken_code,
        language="unknown_lang",
        filepath="test.unknown",
        collection_id="test_col",
    )

    assert len(chunks) > 0
    assert chunks[0].parse_fallback is True
    # Even on fallback, every chunk slice == source
    for chunk in chunks:
        expected_slice = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected_slice
