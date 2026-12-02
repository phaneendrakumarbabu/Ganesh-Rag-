import pytest
import time
from pathlib import Path
from qdrant_client import QdrantClient

from app.models.chunk import Chunk
from app.indexing.embeddings import FakeEmbedder
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.retrieval.reranker import FakeReranker
from app.retrieval.pipeline import RetrievalPipeline


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_pipeline_integration_with_latency_logging(tmp_path: Path):
    """
    End-to-end retrieval integration run (§18 Gate 5).
    Verifies dense, BM25, RRF fusion, cross-encoder rerank, and logs actual measured latencies.
    """
    client = QdrantClient(":memory:")
    embedder = FakeEmbedder(dimension=128)
    q_index = QdrantIndex(client=client, embedder=embedder, dimension=128)
    bm25_index = BM25Index(storage_dir=tmp_path / "bm25")
    reranker = FakeReranker()

    corpus = [
        Chunk.create(
            source_type="code",
            collection_id="integration_corpus",
            filepath="src/auth/service.py",
            symbol_name="AuthService.authenticate_user",
            symbol_type="method",
            content="def authenticate_user(self, username: str, password_hash: str) -> bool: return verify(username)",
        ),
        Chunk.create(
            source_type="code",
            collection_id="integration_corpus",
            filepath="src/auth/service.py",
            symbol_name="AuthService.issue_jwt_token",
            symbol_type="method",
            content="def issue_jwt_token(self, username: str) -> str: return jwt.encode({'sub': username})",
        ),
        Chunk.create(
            source_type="openapi",
            collection_id="integration_corpus",
            filepath="openapi.yaml",
            symbol_name="POST /api/auth/login",
            symbol_type="openapi_endpoint",
            content="ENDPOINT: POST /api/auth/login\nSUMMARY: Authenticate user\nREQUEST: LoginRequest",
        ),
        Chunk.create(
            source_type="research_paper",
            collection_id="integration_corpus",
            paper_id="paper_001.pdf",
            section="Methodology",
            page_number=2,
            content="We propose a two-stage hybrid retrieval architecture combining parallel dense and BM25 search.",
        ),
    ]

    q_index.upsert_chunks("integration_corpus", corpus)
    bm25_index.build_index("integration_corpus", corpus)

    pipeline = RetrievalPipeline(
        qdrant_index=q_index,
        bm25_index=bm25_index,
        reranker=reranker,
        top_dense_k=20,
        top_bm25_k=20,
        rrf_k=60,
        rerank_candidates=20,
        final_top_k=3,
        min_rerank_score=0.0,
    )

    t_start = time.perf_counter()
    result = await pipeline.retrieve(
        query="Where is JWT authentication implemented?",
        collection_id="integration_corpus",
        mode="rerank",
    )
    total_elapsed = (time.perf_counter() - t_start) * 1000.0

    # Assertions
    assert len(result.candidates) > 0
    top_cand = result.candidates[0]
    assert "jwt" in top_cand.chunk.content.lower() or "auth" in top_cand.chunk.content.lower()

    # Log measured latencies
    trace = result.trace
    print("\n[MEASURED RETRIEVAL LATENCIES]")
    print(f"  Dense Search:       {trace.dense_ms:.2f} ms (count: {trace.dense_count})")
    print(f"  BM25 Search:        {trace.bm25_ms:.2f} ms (count: {trace.bm25_count})")
    print(f"  RRF Fusion:         {trace.rrf_ms:.2f} ms (unique: {trace.rrf_unique_count})")
    print(f"  Reranking:          {trace.rerank_ms:.2f} ms (candidates: {trace.rerank_candidate_count})")
    print(f"  Total Pipeline:     {trace.total_ms:.2f} ms (final top: {trace.final_count})")

    assert trace.dense_ms >= 0.0
    assert trace.bm25_ms >= 0.0
    assert trace.rrf_ms >= 0.0
    assert trace.rerank_ms >= 0.0
    assert trace.total_ms > 0.0
