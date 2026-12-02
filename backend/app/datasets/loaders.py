import json
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel
from app.datasets.qa_generator import QACandidate
from app.models.chunk import Chunk


class RetrievalBenchmarkItem(BaseModel):
    query: str
    positive_context: str
    negative_contexts: List[str]
    expected_sources: List[str]


def load_qa_jsonl(path: Path) -> List[QACandidate]:
    if not path.exists():
        return []
    items: List[QACandidate] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(QACandidate(**json.loads(line)))
    return items


def create_retrieval_benchmark_set(
    qa_items: List[QACandidate],
    chunks: List[Chunk],
    negatives_per_query: int = 4,
) -> List[RetrievalBenchmarkItem]:
    """
    Constructs retrieval evaluation pairs (query, positive, negatives).
    """
    chunk_map = {c.chunk_id: c for c in chunks}
    all_chunks = list(chunks)
    benchmark_items: List[RetrievalBenchmarkItem] = []

    for item in qa_items:
        # Find positive chunk matching expected source
        pos_chunk = None
        for c in all_chunks:
            source_tag = c.filepath or c.paper_id or ""
            if any(source_tag in s for s in item.expected_sources):
                pos_chunk = c
                break

        if not pos_chunk and all_chunks:
            pos_chunk = all_chunks[0]

        if not pos_chunk:
            continue

        # Select negative contexts from different documents
        negatives: List[str] = []
        for c in all_chunks:
            if (c.filepath or c.paper_id) != (pos_chunk.filepath or pos_chunk.paper_id):
                negatives.append(c.content)
                if len(negatives) >= negatives_per_query:
                    break

        benchmark_items.append(
            RetrievalBenchmarkItem(
                query=item.question,
                positive_context=pos_chunk.content,
                negative_contexts=negatives,
                expected_sources=item.expected_sources,
            )
        )

    return benchmark_items
