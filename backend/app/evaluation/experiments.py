import asyncio
import hashlib
import json
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel

from app.datasets.qa_generator import QACandidate
from app.datasets.loaders import load_qa_jsonl
from app.datasets.splitter import DatasetSplitter
from app.retrieval.pipeline import RetrievalPipeline
from app.evaluation.retrieval_eval import (
    compute_mrr,
    compute_context_precision_at_k,
    compute_bootstrap_ci,
    compute_latency_percentiles,
    MetricCI,
)
from app.evaluation.ragas_eval import RagasAdapter
from app.generation.llm import LLMProvider, FakeLLM
from app.generation.prompts import SYSTEM_PROMPT, assemble_context_prompt


class ExperimentRow(BaseModel):
    method: str
    mrr: MetricCI
    context_precision: MetricCI
    faithfulness: float
    citation_accuracy: float
    p50_ms: float
    p95_ms: float


class ExperimentRunResult(BaseModel):
    run_id: str
    timestamp: str
    split: str
    num_queries: int
    config_hash: str
    rows: List[ExperimentRow]


class ExperimentRunner:
    """
    Executes 5-method ablation suite on an identical evaluation set (§10b).
    Outputs JSON, Markdown, and LaTeX tables.
    """

    METHODS = [
        ("Dense only", "dense"),
        ("BM25 only", "bm25"),
        ("Dense + BM25", "hybrid"),
        ("+ RRF", "rrf"),
        ("+ Cross-Encoder", "rerank"),
    ]

    def __init__(
        self,
        pipeline: RetrievalPipeline,
        llm_provider: Optional[LLMProvider] = None,
        output_dir: Optional[Path] = None,
    ):
        self.pipeline = pipeline
        self.llm = llm_provider or FakeLLM()
        self.output_dir = output_dir or Path("research_dataset/evaluation/results")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ragas = RagasAdapter()

    async def run_ablation(
        self,
        qa_items: List[QACandidate],
        split_name: str = "validation",
        top_k: int = 5,
        allow_final: bool = False,
    ) -> ExperimentRunResult:
        if split_name == "test" and not allow_final:
            raise PermissionError(
                "Test split evaluation requires the --final flag. "
                "Every access is strictly audited in evaluation/test_access.log (§10a)."
            )

        if split_name == "test" and allow_final:
            log_dir = Path("research_dataset/evaluation")
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = log_dir / "test_access.log"
            timestamp_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            with log_file.open("a", encoding="utf-8") as f:
                f.write(f"[{timestamp_iso}] run_ablation accessed test split: {len(qa_items)} items, top_k={top_k}\n")

        run_id = f"run_{uuid.uuid4().hex[:8]}"
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        config_hash = hashlib.sha256(f"{split_name}_{len(qa_items)}_{top_k}".encode()).hexdigest()[:12]

        rows: List[ExperimentRow] = []

        for display_name, mode in self.METHODS:
            ranks: List[Optional[int]] = []
            retrieved_sources_all: List[List[str]] = []
            expected_sources_all: List[List[str]] = []
            latencies: List[float] = []
            faithfulness_list: List[float] = []
            cit_acc_list: List[float] = []

            for item in qa_items:
                target_col = item.source_paper or item.filepath or "default"
                t0 = time.perf_counter()
                res = await self.pipeline.retrieve(
                    query=item.question,
                    collection_id=target_col,
                    mode=mode,
                    top_k=top_k,
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                latencies.append(elapsed_ms)

                retrieved_sources = [
                    c.chunk.filepath or c.chunk.paper_id or c.chunk.filename or ""
                    for c in res.candidates
                ]
                retrieved_sources_all.append(retrieved_sources)
                expected_sources_all.append(item.expected_sources)

                # Find rank of first hit
                hit_rank = None
                for rank, src in enumerate(retrieved_sources, start=1):
                    if any(exp in src or src in exp for exp in item.expected_sources):
                        hit_rank = rank
                        break
                ranks.append(hit_rank)

                # Evaluate generation with LLM and RagasAdapter dynamically
                retrieved_chunks = [c.chunk for c in res.candidates]
                prompt = assemble_context_prompt(res.candidates)
                user_content = f"{prompt}\n\nQUESTION: {item.question}" if prompt else f"QUESTION: {item.question}"
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ]
                gen_answer = await self.llm.generate(messages)
                gen_metrics = self.ragas.evaluate_generation(
                    question=item.question,
                    answer=gen_answer,
                    retrieved_chunks=retrieved_chunks,
                )
                faithfulness_list.append(gen_metrics.faithfulness)
                cit_acc_list.append(gen_metrics.citation_accuracy)

            # Compute metric values
            item_mrrs = [1.0 / r if (r is not None and r > 0) else 0.0 for r in ranks]
            mrr_ci = compute_bootstrap_ci(item_mrrs)

            # Compute precision for each query
            item_precisions = []
            for ret, exp in zip(retrieved_sources_all, expected_sources_all):
                p = compute_context_precision_at_k([ret], [exp], k=top_k)
                item_precisions.append(p)
            cp_ci = compute_bootstrap_ci(item_precisions)

            p50, p95 = compute_latency_percentiles(latencies)

            mean_faithfulness = sum(faithfulness_list) / len(faithfulness_list) if faithfulness_list else 0.0
            mean_cit_acc = sum(cit_acc_list) / len(cit_acc_list) if cit_acc_list else 0.0

            rows.append(
                ExperimentRow(
                    method=display_name,
                    mrr=mrr_ci,
                    context_precision=cp_ci,
                    faithfulness=round(mean_faithfulness, 4),
                    citation_accuracy=round(mean_cit_acc, 4),
                    p50_ms=p50,
                    p95_ms=p95,
                )
            )

        result = ExperimentRunResult(
            run_id=run_id,
            timestamp=timestamp,
            split=split_name,
            num_queries=len(qa_items),
            config_hash=config_hash,
            rows=rows,
        )

        self._export_results(result)
        return result

    def _export_results(self, result: ExperimentRunResult):
        base_path = self.output_dir / result.run_id

        # 1. Export JSON
        (base_path.with_suffix(".json")).write_text(
            result.model_dump_json(indent=2), encoding="utf-8"
        )

        # 2. Export Markdown table
        md_lines = [
            f"# Retrieval Ablation Benchmark ({result.run_id})",
            f"**Split:** {result.split} | **Queries:** {result.num_queries} | **Date:** {result.timestamp}",
            "",
            "| Method | MRR (95% CI) | P@K (95% CI) | Faithfulness | CitAcc | p50/p95 ms |",
            "|---|---|---|---|---|---|",
        ]
        for r in result.rows:
            mrr_str = f"{r.mrr.mean:.4f} [{r.mrr.ci_lower:.4f}, {r.mrr.ci_upper:.4f}]"
            cp_str = f"{r.context_precision.mean:.4f} [{r.context_precision.ci_lower:.4f}, {r.context_precision.ci_upper:.4f}]"
            lat_str = f"{r.p50_ms:.1f} / {r.p95_ms:.1f}"
            md_lines.append(
                f"| {r.method} | {mrr_str} | {cp_str} | {r.faithfulness:.4f} | {r.citation_accuracy:.4f} | {lat_str} |"
            )
        (base_path.with_suffix(".md")).write_text("\n".join(md_lines), encoding="utf-8")

        # 3. Export LaTeX table
        tex_lines = [
            r"\begin{table}[htbp]",
            r"\centering",
            r"\caption{Ablation of Retrieval Stages on " + result.split + r" Split}",
            r"\label{tab:ablation_" + result.run_id + r"}",
            r"\begin{tabular}{lccccc}",
            r"\toprule",
            r"Method & MRR & P@K & Faithfulness & CitAcc & p50/p95 (ms) \\",
            r"\midrule",
        ]
        for r in result.rows:
            lat_str = f"{r.p50_ms:.1f} / {r.p95_ms:.1f}"
            tex_lines.append(
                f"{r.method} & {r.mrr.mean:.4f} & {r.context_precision.mean:.4f} & "
                f"{r.faithfulness:.4f} & {r.citation_accuracy:.4f} & {lat_str} \\\\"
            )
        tex_lines.extend([
            r"\bottomrule",
            r"\end{tabular}",
            r"\end{table}",
        ])
        (base_path.with_suffix(".tex")).write_text("\n".join(tex_lines), encoding="utf-8")
