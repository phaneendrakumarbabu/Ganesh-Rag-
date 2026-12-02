from pathlib import Path
import pytest
from qdrant_client import QdrantClient

from app.models.chunk import Chunk
from app.indexing.embeddings import FakeEmbedder
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.retrieval.candidate import Candidate
from app.retrieval.rrf import compute_rrf
from app.retrieval.reranker import FakeReranker
from app.retrieval.pipeline import RetrievalPipeline


def test_rrf_rank_only_formula():
    c1 = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="a.py",
        content="first code chunk",
    )
    c2 = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="b.py",
        content="second code chunk",
    )
    chunk_map = {c1.chunk_id: c1, c2.chunk_id: c2}

    # Dense: c1 is rank 1, c2 is rank 2
    dense_res = [(c1, 0.95, 1), (c2, 0.40, 2)]
    # BM25: c2 is rank 1, c1 is rank 2
    bm25_res = [(c2.chunk_id, 12.5, 1), (c1.chunk_id, 3.2, 2)]

    candidates = compute_rrf(dense_res, bm25_res, chunk_map, k=60)
    assert len(candidates) == 2

    # Both have rank 1 and rank 2 -> RRF score = 1/(60+1) + 1/(60+2)
    expected_score = round((1.0 / 61) + (1.0 / 62), 6)
    for cand in candidates:
        assert round(cand.rrf_score, 6) == expected_score
        assert "D#" in cand.rank_badge and "B#" in cand.rank_badge


@pytest.mark.asyncio
async def test_retrieval_pipeline_stages(tmp_path: Path):
    client = QdrantClient(":memory:")
    embedder = FakeEmbedder(dimension=64)
    q_index = QdrantIndex(client=client, embedder=embedder, dimension=64)
    bm25_index = BM25Index(storage_dir=tmp_path / "bm25")
    reranker = FakeReranker()

    chunks = [
        Chunk.create(
            source_type="code",
            collection_id="test_repo",
            filepath="src/auth.py",
            symbol_name="authenticate_user",
            content="def authenticate_user(username, password_hash): return verify_credentials(username)",
        ),
        Chunk.create(
            source_type="code",
            collection_id="test_repo",
            filepath="src/token.py",
            symbol_name="issue_jwt_token",
            content="def issue_jwt_token(user_id): return create_jwt(user_id)",
        ),
        Chunk.create(
            source_type="documentation",
            collection_id="test_repo",
            filepath="README.md",
            symbol_name="architecture",
            content="Authentication architecture uses JWT tokens issued by auth service.",
        ),
    ]

    q_index.upsert_chunks("test_repo", chunks)
    bm25_index.build_index("test_repo", chunks)

    pipeline = RetrievalPipeline(
        qdrant_index=q_index,
        bm25_index=bm25_index,
        reranker=reranker,
        top_dense_k=10,
        top_bm25_k=10,
        rrf_k=60,
        final_top_k=3,
        min_rerank_score=0.0,
    )

    # 1. Test Dense Mode
    res_dense = await pipeline.retrieve(
        query="authenticate credentials",
        collection_id="test_repo",
        mode="dense",
    )
    assert len(res_dense.candidates) > 0
    assert res_dense.trace.mode == "dense"
    assert res_dense.trace.dense_ms >= 0

    # 2. Test BM25 Mode
    res_bm25 = await pipeline.retrieve(
        query="authenticate credentials",
        collection_id="test_repo",
        mode="bm25",
    )
    assert len(res_bm25.candidates) > 0
    assert res_bm25.trace.mode == "bm25"
    assert res_bm25.trace.bm25_ms >= 0

    # 3. Test Full Rerank Pipeline Mode
    res_rerank = await pipeline.retrieve(
        query="authenticate credentials",
        collection_id="test_repo",
        mode="rerank",
    )
    assert len(res_rerank.candidates) > 0
    assert res_rerank.trace.dense_count > 0
    assert res_rerank.trace.bm25_count > 0
    assert res_rerank.trace.rrf_unique_count > 0
    assert res_rerank.trace.rerank_candidate_count > 0
    assert res_rerank.trace.final_count > 0
    assert res_rerank.trace.total_ms > 0
    assert res_rerank.candidates[0].rerank_score is not None


@pytest.mark.asyncio
async def test_retrieval_insufficient_evidence_path(tmp_path: Path):
    client = QdrantClient(":memory:")
    embedder = FakeEmbedder(dimension=64)
    q_index = QdrantIndex(client=client, embedder=embedder, dimension=64)
    bm25_index = BM25Index(storage_dir=tmp_path / "bm25")
    reranker = FakeReranker()

    chunk = Chunk.create(
        source_type="code",
        collection_id="test_col",
        filepath="foo.py",
        content="irrelevant content",
    )
    q_index.upsert_chunks("test_col", [chunk])
    bm25_index.build_index("test_col", [chunk])

    # Set min_rerank_score to an impossibly high threshold
    pipeline = RetrievalPipeline(
        qdrant_index=q_index,
        bm25_index=bm25_index,
        reranker=reranker,
        min_rerank_score=0.999,
    )

    res = await pipeline.retrieve(
        query="quantum computing entanglement",
        collection_id="test_col",
        mode="rerank",
    )

    assert len(res.candidates) == 0
    assert res.trace.insufficient_evidence is True
