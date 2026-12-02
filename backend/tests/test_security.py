import io
import zipfile
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.ingestion.repository_scanner import RepositoryScanner, SecurityError
from app.api.deps import RateLimiter, Principal
from app.indexing.qdrant import QdrantIndex
from app.indexing.embeddings import FakeEmbedder
from app.models.chunk import Chunk

client = TestClient(app)


def test_path_traversal_rejection(tmp_path):
    """§14: ZIP archives attempting directory traversal must be strictly blocked."""
    zip_path = tmp_path / "traversal.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../../etc/passwd", "root:x:0:0::/root:/bin/bash")

    scanner = RepositoryScanner()
    with pytest.raises((SecurityError, ValueError)):
        scanner.safe_extract_zip(zip_path)


def test_zip_bomb_rejection(tmp_path):
    """§14: Highly compressed archives exceeding compression ratio must be blocked."""
    zip_path = tmp_path / "bomb.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 2 MB of zeroes compresses to ~2 KB (> 1000:1 ratio)
        zf.writestr("zeroes.txt", b"\x00" * (2 * 1024 * 1024))

    scanner = RepositoryScanner(max_archive_ratio=10)
    with pytest.raises((SecurityError, ValueError)):
        scanner.safe_extract_zip(zip_path)


def test_magic_byte_validation():
    """§14: Files without valid magic bytes must be rejected with 400."""
    fake_data = b"This is not a zip file or valid archive."
    response = client.post(
        "/api/ingest",
        files={"file": ("malicious.zip", fake_data, "application/zip")},
    )
    assert response.status_code == 400
    assert "magic bytes" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_rate_limiter():
    """§14: Rate limiter enforces maximum requests per minute and raises 429."""
    limiter = RateLimiter(requests_per_minute=3)
    principal = Principal(user_id="test_rate_user")

    # 3 requests allowed
    for _ in range(3):
        assert await limiter(principal) is True

    # 4th request must be rejected with 429
    with pytest.raises(Exception) as exc_info:
        await limiter(principal)
    assert exc_info.value.status_code == 429


def test_multitenant_collection_isolation():
    """§14: Ensure collection A queries NEVER return candidates from collection B."""
    embedder = FakeEmbedder(dimension=1024)
    qdrant = QdrantIndex(location=":memory:", embedder=embedder)

    chunk_a = Chunk.create(
        collection_id="tenant_alpha",
        source_type="code",
        content="Secret Alpha keys: 12345",
        filepath="secrets.py",
    )
    chunk_b = Chunk.create(
        collection_id="tenant_beta",
        source_type="code",
        content="Beta public info: hello",
        filepath="public.py",
    )

    qdrant.upsert_chunks("tenant_alpha", [chunk_a])
    qdrant.upsert_chunks("tenant_beta", [chunk_b])

    # Query tenant_beta using tenant_alpha text
    results = qdrant.search("tenant_beta", "Secret Alpha keys", top_k=10)
    for c, score, rank in results:
        assert c.collection_id == "tenant_beta"
        assert "Alpha" not in c.content


def test_cors_headers():
    """§14: Strict CORS headers verified."""
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers
