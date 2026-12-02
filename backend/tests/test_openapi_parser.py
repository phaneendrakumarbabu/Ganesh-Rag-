from pathlib import Path
from app.ingestion.openapi_parser import OpenAPIParser


def test_openapi_yaml_parsing():
    yaml_path = Path(__file__).parent / "fixtures/sample_repo/openapi.yaml"
    content = yaml_path.read_text(encoding="utf-8")

    parser = OpenAPIParser()
    chunks = parser.parse_openapi(
        raw_content=content,
        filepath="openapi.yaml",
        collection_id="test_col",
    )

    assert len(chunks) >= 2
    symbols = [c.symbol_name for c in chunks]
    assert "POST /api/auth/login" in symbols
    assert "LoginRequest" in symbols

    endpoint_chunk = next(c for c in chunks if c.symbol_name == "POST /api/auth/login")
    assert endpoint_chunk.symbol_type == "openapi_endpoint"
    assert "ENDPOINT: POST /api/auth/login" in endpoint_chunk.content


def test_openapi_json_parsing():
    json_path = Path(__file__).parent / "fixtures/sample_repo/openapi.json"
    content = json_path.read_text(encoding="utf-8")

    parser = OpenAPIParser()
    chunks = parser.parse_openapi(
        raw_content=content,
        filepath="openapi.json",
        collection_id="test_col",
    )

    assert len(chunks) >= 2
    symbols = [c.symbol_name for c in chunks]
    assert "GET /api/users" in symbols
    assert "User" in symbols
