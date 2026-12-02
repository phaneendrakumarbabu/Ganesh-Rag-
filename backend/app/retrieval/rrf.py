from typing import Dict, List, Tuple
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate


def compute_rrf(
    dense_results: List[Tuple[Chunk, float, int]],  # (chunk, score, rank)
    bm25_results: List[Tuple[str, float, int]],    # (chunk_id, score, rank)
    chunk_map: Dict[str, Chunk],
    k: int = 60,
    dense_weight: float = 1.0,
    bm25_weight: float = 1.0,
) -> List[Candidate]:
    """
    Reciprocal Rank Fusion (§7) with optional intent-aware branch weighting.
    RRF score = dense_weight / (k + dense_rank) + bm25_weight / (k + bm25_rank).
    Strict rule: operates ONLY on ranks, NEVER compares raw dense and BM25 scores.
    """
    candidates_by_id: Dict[str, Candidate] = {}

    # Incorporate dense candidates
    for chunk, score, rank in dense_results:
        cid = chunk.chunk_id
        chunk_map[cid] = chunk
        candidates_by_id[cid] = Candidate(
            chunk_id=cid,
            chunk=chunk,
            dense_rank=rank,
            dense_score=score,
            rrf_score=dense_weight / (k + rank),
        )

    # Incorporate BM25 candidates
    for cid, score, rank in bm25_results:
        rrf_component = bm25_weight / (k + rank)
        if cid in candidates_by_id:
            cand = candidates_by_id[cid]
            cand.bm25_rank = rank
            cand.bm25_score = score
            cand.rrf_score += rrf_component
        else:
            chunk = chunk_map.get(cid)
            if chunk:
                candidates_by_id[cid] = Candidate(
                    chunk_id=cid,
                    chunk=chunk,
                    bm25_rank=rank,
                    bm25_score=score,
                    rrf_score=rrf_component,
                )

    # Sort descending by RRF score, breaking ties by min rank then chunk_id
    sorted_candidates = sorted(
        candidates_by_id.values(),
        key=lambda c: (
            -c.rrf_score,
            min(r for r in (c.dense_rank, c.bm25_rank) if r is not None),
            c.chunk_id,
        ),
    )

    return sorted_candidates
