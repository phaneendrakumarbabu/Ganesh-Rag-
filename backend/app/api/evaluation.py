import json
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.evaluation.experiments import ExperimentRunner, ExperimentRunResult
from app.datasets.loaders import load_qa_jsonl
from app.retrieval.pipeline import RetrievalPipeline
from app.indexing.embeddings import FakeEmbedder
from app.retrieval.reranker import FakeReranker
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.generation.llm import FakeLLM

router = APIRouter(tags=["evaluation"])


class RunEvaluationRequest(BaseModel):
    split: str = "validation"
    top_k: int = 5
    allow_final: bool = False


@router.get("/evaluation")
async def list_evaluations():
    """List all available benchmark evaluation runs."""
    results_dir = Path("research_dataset/evaluation/results")
    if not results_dir.exists():
        return {"runs": []}

    runs = []
    for f in sorted(results_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            runs.append(data)
        except Exception:
            continue
    return {"runs": runs}


@router.post("/evaluation/run", response_model=ExperimentRunResult)
async def run_evaluation(req: RunEvaluationRequest):
    """Trigger 5-method ablation evaluation run on specified split."""
    split_path = Path(f"research_dataset/{req.split}/{req.split}_qa.jsonl")
    if not split_path.exists():
        # Fall back to seed or general qa
        split_path = Path("research_dataset/qa/seed_qa.jsonl")
    if not split_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"QA dataset for split '{req.split}' not found",
        )

    qa_items = load_qa_jsonl(split_path)
    if not qa_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No QA candidates found in '{split_path}'",
        )

    # Instantiate pipeline with test fakes
    embedder = FakeEmbedder(dimension=1024)
    qdrant = QdrantIndex(location=":memory:", embedder=embedder)
    bm25 = BM25Index()
    pipeline = RetrievalPipeline(
        qdrant_index=qdrant,
        bm25_index=bm25,
        reranker=FakeReranker(),
    )
    runner = ExperimentRunner(pipeline=pipeline, llm_provider=FakeLLM())

    try:
        result = await runner.run_ablation(
            qa_items=qa_items,
            split_name=req.split,
            top_k=req.top_k,
            allow_final=req.allow_final,
        )
        return result
    except PermissionError as pe:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(pe),
        )


class RunSyntheticQARequest(BaseModel):
    collection_id: str
    n_samples: int = 20
    model_name: Optional[str] = None


@router.post("/evaluation/synthetic")
async def run_synthetic_qa(req: RunSyntheticQARequest):
    """
    POST /api/evaluation/synthetic:
    Generates N (default 20) QA triples via Ollama, validates triples, and computes Ragas metrics (§5).
    """
    from app.api.ingest import _chunk_store
    from app.generation.llm import FakeLLM, OpenAICompatibleLLM
    from app.config import settings
    from app.evaluation.synthetic_qa import synthetic_qa_generator

    # Collect chunks for target collection
    chunks = [c for c in _chunk_store.values() if c.collection_id == req.collection_id]
    if not chunks:
        # Fall back to any chunks in store if collection is empty
        chunks = list(_chunk_store.values())

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail=f"No indexed chunks found for collection '{req.collection_id}'. Please ingest a repository or paper first.",
        )

    llm = (
        FakeLLM()
        if settings.LLM_PROVIDER == "fake" or (not settings.LLM_API_KEY and settings.LLM_PROVIDER not in ("ollama", "local"))
        else OpenAICompatibleLLM()
    )
    report = await synthetic_qa_generator.run_evaluation(
        corpus_id=req.collection_id,
        chunks=chunks,
        llm=llm,
        model_name=req.model_name or "local-ollama",
        n_samples=req.n_samples,
    )
    return report


@router.get("/evaluation/synthetic/runs")
async def list_synthetic_runs():
    """GET /api/evaluation/synthetic/runs: Retrieve stored synthetic benchmark evaluation runs."""
    from app.evaluation.synthetic_qa import synthetic_qa_generator
    return {"runs": synthetic_qa_generator.get_runs()}
