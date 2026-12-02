from pathlib import Path
from qdrant_client import QdrantClient

from app.models.chunk import Chunk
from app.indexing.embeddings import FakeEmbedder
from app.indexing.tokenizers import tokenize_code, tokenize_text, split_identifier_subtokens
from app.indexing.bm25 import BM25Index
from app.indexing.qdrant import QdrantIndex


def test_code_tokenizer_rules():
    code_snippet = "const userProfile = await fetchUserProfile('/api/v1/auth', --timeout-ms, MAX_RETRIES);"
    tokens = tokenize_code(code_snippet)

    # Subtoken extraction
    assert "user" in tokens
    assert "profile" in tokens
    assert "fetch" in tokens
    # Whole tokens
    assert "userprofile" in tokens
    assert "fetchuserprofile" in tokens
    # Paths and segments
    assert "/api/v1/auth" in tokens
    assert "api" in tokens
    assert "auth" in tokens
    # CLI flags
    assert "--timeout-ms" in tokens
    assert "timeout-ms" in tokens
    # ENV_VARS
    assert "max_retries" in tokens


def test_text_tokenizer_rules():
    text = "Dense vector embeddings frequently fail on technical vocabulary."
    tokens = tokenize_text(text)

    assert "dense" in tokens
    assert "vector" in tokens
    assert "embeddings" in tokens
    assert "dense_vector" in tokens  # Bigram preserved
    # Stopwords like 'on' filtered
    assert "on" not in tokens


def test_bm25_index_lifecycle(tmp_path: Path):
    chunks = [
        Chunk.create(
            source_type="code",
            collection_id="col1",
            filepath="src/auth.py",
            symbol_name="authenticate_user",
            content="def authenticate_user(username, password): return True",
        ),
        Chunk.create(
            source_type="code",
            collection_id="col1",
            filepath="src/database.py",
            symbol_name="connect_db",
            content="def connect_db(): return Connection()",
        ),
    ]

    bm25 = BM25Index(storage_dir=tmp_path / "bm25")
    bm25.build_index("col1", chunks)

    # Query loaded index
    results = bm25.query("col1", "authenticate password", top_k=5)
    assert len(results) > 0
    assert results[0][0] == chunks[0].chunk_id

    # Test lazy reload from disk
    new_bm25 = BM25Index(storage_dir=tmp_path / "bm25")
    results_reloaded = new_bm25.query("col1", "connect database", top_k=5)
    assert len(results_reloaded) > 0
    assert results_reloaded[0][0] == chunks[1].chunk_id


def test_qdrant_idempotent_upsert():
    client = QdrantClient(":memory:")
    embedder = FakeEmbedder(dimension=64)
    q_index = QdrantIndex(client=client, embedder=embedder, dimension=64)

    chunk1 = Chunk.create(
        source_type="code",
        collection_id="tenant_A",
        filepath="src/foo.py",
        symbol_name="foo",
        content="def foo(): return 1",
    )
    chunk2 = Chunk.create(
        source_type="code",
        collection_id="tenant_A",
        filepath="src/bar.py",
        symbol_name="bar",
        content="def bar(): return 2",
    )

    # First upsert: both are new
    count1 = q_index.upsert_chunks("tenant_A", [chunk1, chunk2])
    assert count1 == 2

    # Second upsert identical chunks: both skipped
    count2 = q_index.upsert_chunks("tenant_A", [chunk1, chunk2])
    assert count2 == 0

    # Modify chunk2 content: only chunk2 upserted
    chunk2_modified = Chunk.create(
        source_type="code",
        collection_id="tenant_A",
        filepath="src/bar.py",
        symbol_name="bar",
        content="def bar(): return 42",  # changed content
    )
    count3 = q_index.upsert_chunks("tenant_A", [chunk1, chunk2_modified])
    assert count3 == 1


def test_qdrant_tenant_isolation():
    client = QdrantClient(":memory:")
    embedder = FakeEmbedder(dimension=64)
    q_index = QdrantIndex(client=client, embedder=embedder, dimension=64)

    chunk_A = Chunk.create(
        source_type="code",
        collection_id="col_alpha",
        filepath="secret_alpha.py",
        symbol_name="alpha_secret",
        content="ALPHA_PROPRIETARY_KEY = 123",
    )
    chunk_B = Chunk.create(
        source_type="code",
        collection_id="col_beta",
        filepath="secret_beta.py",
        symbol_name="beta_secret",
        content="BETA_PROPRIETARY_KEY = 456",
    )

    q_index.upsert_chunks("col_alpha", [chunk_A])
    q_index.upsert_chunks("col_beta", [chunk_B])

    # Search in col_alpha must NEVER return chunk from col_beta
    results_A = q_index.search(collection_id="col_alpha", query="PROPRIETARY_KEY", top_k=10)
    assert len(results_A) == 1
    assert results_A[0][0].collection_id == "col_alpha"
    assert results_A[0][0].chunk_id == chunk_A.chunk_id
    assert not any(c.collection_id == "col_beta" for c, _, _ in results_A)

    # Search in col_beta must NEVER return chunk from col_alpha
    results_B = q_index.search(collection_id="col_beta", query="PROPRIETARY_KEY", top_k=10)
    assert len(results_B) == 1
    assert results_B[0][0].collection_id == "col_beta"
    assert results_B[0][0].chunk_id == chunk_B.chunk_id
    assert not any(c.collection_id == "col_alpha" for c, _, _ in results_B)
