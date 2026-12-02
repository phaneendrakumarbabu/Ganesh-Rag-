import os
import re
import pytest
from pathlib import Path

from app.datasets.qa_generator import QACandidate
from app.datasets.loaders import load_qa_jsonl
from app.datasets.splitter import DatasetSplitter
from app.evaluation.retrieval_eval import (
    compute_mrr,
    compute_context_precision_at_k,
    compute_bootstrap_ci,
    compute_latency_percentiles,
)
from app.evaluation.ragas_eval import RagasAdapter
from app.evaluation.experiments import ExperimentRunner
from app.models.chunk import Chunk
from app.indexing.embeddings import FakeEmbedder
from app.indexing.bm25 import BM25Index
from app.indexing.qdrant import QdrantIndex
from app.retrieval.reranker import FakeReranker
from app.retrieval.pipeline import RetrievalPipeline
from app.generation.llm import FakeLLM


def test_metric_computations():
    """Verify deterministic retrieval metrics and bootstrap CIs."""
    # MRR
    retrieved = [
        ["doc_a", "doc_b", "doc_c"],
        ["doc_x", "doc_y", "doc_z"],
        ["doc_1", "doc_2", "doc_3"],
    ]
    expected = [
        ["doc_a"],         # rank 1 -> 1.0
        ["doc_y"],         # rank 2 -> 0.5
        ["doc_nonexistent"] # none -> 0.0
    ]
    mrr = compute_mrr(retrieved, expected)
    # Expected: (1.0 + 0.5 + 0.0) / 3 = 0.5
    assert abs(mrr - 0.5) < 1e-4

    # Context precision@K
    cp = compute_context_precision_at_k(retrieved, expected, k=3)
    assert 0.0 <= cp <= 1.0

    # Bootstrap CI
    ci = compute_bootstrap_ci([0.5, 0.6, 0.7, 0.8, 0.9], n_resamples=200, seed=42)
    assert ci.ci_lower <= ci.mean <= ci.ci_upper

    # Latencies
    p50, p95 = compute_latency_percentiles([10.0, 20.0, 30.0, 40.0, 50.0])
    assert p50 == 30.0
    assert p95 >= p50


def test_ragas_adapter_grounding():
    """Verify citation validity and faithfulness calculation."""
    adapter = RagasAdapter()
    chunk = Chunk.create(
        collection_id="test",
        source_type="code",
        content="def authenticate(token): return True",
        filepath="src/auth.py",
        start_line=10,
        end_line=20,
    )

    # Valid citation
    answer_valid = "Authentication is handled here [Source: src/auth.py#L10-L20]."
    m_valid = adapter.evaluate_generation("Where is auth?", answer_valid, [chunk])
    assert m_valid.faithfulness == 1.0
    assert m_valid.citation_accuracy == 1.0
    assert m_valid.invalid_citations == 0

    # Invalid citation
    answer_invalid = "Authentication is handled here [Source: src/other.py#L1-L5]."
    m_invalid = adapter.evaluate_generation("Where is auth?", answer_invalid, [chunk])
    assert m_invalid.citation_accuracy == 0.0
    assert m_invalid.invalid_citations == 1

    # Refusal
    answer_refusal = "I could not find sufficient evidence to answer."
    m_refusal = adapter.evaluate_generation("Query", answer_refusal, [chunk])
    assert m_refusal.faithfulness == 1.0
    assert m_refusal.answer_failures == 0


@pytest.mark.asyncio
async def test_ablation_validation_run(tmp_path):
    """
    Phase 8 Gate:
    Run 5-experiment ablation on validation split;
    Verify JSON, Markdown, and LaTeX table outputs.
    """
    # 1. Setup indexed pipeline
    embedder = FakeEmbedder(dimension=1024)
    qdrant = QdrantIndex(location=":memory:", embedder=embedder)
    bm25 = BM25Index()
    reranker = FakeReranker()
    pipeline = RetrievalPipeline(
        qdrant_index=qdrant,
        bm25_index=bm25,
        reranker=reranker,
    )

    chunks = [
        Chunk.create(
            collection_id="paper_001.pdf",
            source_type="research_paper",
            content="Dense retrieval maps queries and documents to dense vectors.",
            paper_id="paper_001.pdf",
            page_number=1,
            section="Introduction",
        ),
        Chunk.create(
            collection_id="paper_001.pdf",
            source_type="research_paper",
            content="Lexical BM25 matching relies on exact term frequencies and inverse document frequencies.",
            paper_id="paper_001.pdf",
            page_number=2,
            section="Methods",
        ),
        Chunk.create(
            collection_id="src/auth.py",
            source_type="code",
            content="def verify_jwt(token: str):\n    return decode(token)",
            filepath="src/auth.py",
            start_line=1,
            end_line=2,
        ),
    ]

    for c in chunks:
        qdrant.upsert_chunks(c.collection_id, [c])
        bm25.index_chunks(c.collection_id, [c])

    # 2. QA items for validation
    qa_items = [
        QACandidate(
            question="What is dense retrieval?",
            ground_truth="Maps queries and docs to vectors.",
            source_type="research_paper",
            source_paper="paper_001.pdf",
            expected_sources=["paper_001.pdf"],
        ),
        QACandidate(
            question="Where is JWT verification implemented?",
            ground_truth="verify_jwt function",
            source_type="code",
            filepath="src/auth.py",
            expected_sources=["src/auth.py"],
        ),
    ]

    # Fake LLM answering with valid citation
    fake_llm = FakeLLM(default_response="Details found in [Source: paper_001.pdf#Page=1, Section=Introduction].")
    runner = ExperimentRunner(pipeline=pipeline, llm_provider=fake_llm, output_dir=tmp_path)

    # 3. Run ablation on validation
    result = await runner.run_ablation(qa_items, split_name="validation", top_k=3)

    assert result.num_queries == 2
    assert len(result.rows) == 5
    expected_methods = ["Dense only", "BM25 only", "Dense + BM25", "+ RRF", "+ Cross-Encoder"]
    for row, expected_name in zip(result.rows, expected_methods):
        assert row.method == expected_name
        assert 0.0 <= row.mrr.mean <= 1.0
        assert 0.0 <= row.context_precision.mean <= 1.0
        assert 0.0 <= row.faithfulness <= 1.0
        assert 0.0 <= row.citation_accuracy <= 1.0
        assert row.p50_ms >= 0.0
        assert row.p95_ms >= row.p50_ms

    # 4. Verify exported files: .json, .md, .tex
    json_file = tmp_path / f"{result.run_id}.json"
    md_file = tmp_path / f"{result.run_id}.md"
    tex_file = tmp_path / f"{result.run_id}.tex"

    assert json_file.exists(), "JSON output missing"
    assert md_file.exists(), "Markdown output missing"
    assert tex_file.exists(), "LaTeX output missing"

    md_content = md_file.read_text(encoding="utf-8")
    assert "| Method | MRR (95% CI) | P@K (95% CI) | Faithfulness | CitAcc | p50/p95 ms |" in md_content
    for m in expected_methods:
        assert m in md_content

    tex_content = tex_file.read_text(encoding="utf-8")
    assert r"\begin{table}" in tex_content
    assert r"\toprule" in tex_content


@pytest.mark.asyncio
async def test_test_split_final_gate(tmp_path):
    """
    Test split evaluated only via --final flag;
    Every access appended to evaluation/test_access.log.
    """
    embedder = FakeEmbedder(dimension=1024)
    qdrant = QdrantIndex(location=":memory:", embedder=embedder)
    bm25 = BM25Index()
    reranker = FakeReranker()
    pipeline = RetrievalPipeline(
        qdrant_index=qdrant,
        bm25_index=bm25,
        reranker=reranker,
    )
    runner = ExperimentRunner(pipeline=pipeline, llm_provider=FakeLLM(), output_dir=tmp_path)
    qa_items = [
        QACandidate(
            question="What is RRF?",
            ground_truth="Reciprocal rank fusion",
            source_type="research_paper",
            expected_sources=["paper_001.pdf"],
        )
    ]

    # Without allow_final -> PermissionError
    with pytest.raises(PermissionError) as exc_info:
        await runner.run_ablation(qa_items, split_name="test", allow_final=False)
    assert "requires the --final flag" in str(exc_info.value)

    # With allow_final -> succeeds and logs access
    result = await runner.run_ablation(qa_items, split_name="test", allow_final=True)
    assert result.split == "test"

    log_path = Path("research_dataset/evaluation/test_access.log")
    assert log_path.exists()
    assert "accessed test split" in log_path.read_text(encoding="utf-8")


def test_no_hard_coded_metrics_grep():
    """
    Grep test (§10b):
    Scans codebase to guarantee evaluation code does not contain hard-coded benchmark metrics.
    """
    experiments_file = Path("backend/app/evaluation/experiments.py")
    content = experiments_file.read_text(encoding="utf-8")
    suspicious_patterns = [
        r"mrr\s*=\s*0\.\d+",
        r"context_precision\s*=\s*0\.\d+",
        r"faithfulness\s*=\s*0\.\d+",
        r"citation_accuracy\s*=\s*0\.\d+",
    ]

    for pat in suspicious_patterns:
        matches = re.findall(pat, content)
        assert len(matches) == 0, f"Found hard-coded benchmark metric pattern '{pat}' in experiments.py: {matches}"
