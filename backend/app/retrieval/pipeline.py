import asyncio
import time
from typing import Dict, List, Optional, Tuple, Union
from pydantic import BaseModel, Field

from app.config import settings
from app.models.chunk import Chunk
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.retrieval.candidate import Candidate
from app.retrieval.rrf import compute_rrf
from app.retrieval.reranker import Reranker


class RetrievalTrace(BaseModel):
    query: str
    collection_id: str
    mode: str
    dense_count: int = 0
    bm25_count: int = 0
    rrf_unique_count: int = 0
    rerank_candidate_count: int = 0
    final_count: int = 0
    dense_ms: float = 0.0
    bm25_ms: float = 0.0
    rrf_ms: float = 0.0
    rerank_ms: float = 0.0
    total_ms: float = 0.0
    insufficient_evidence: bool = False
    dense_weight: float = 0.5
    bm25_weight: float = 0.5
    intent_label: str = "balanced"
    tokens_before: int = 0
    tokens_after: int = 0
    hyde_applied: bool = False
    dependency_expanded_count: int = 0


class RetrievalResult(BaseModel):
    candidates: List[Candidate]
    trace: RetrievalTrace


class RetrievalPipeline:
    def __init__(
        self,
        qdrant_index: QdrantIndex,
        bm25_index: BM25Index,
        reranker: Reranker,
        top_dense_k: int = settings.TOP_DENSE_K,
        top_bm25_k: int = settings.TOP_BM25_K,
        rrf_k: int = settings.RRF_K,
        rerank_candidates: int = settings.RERANK_CANDIDATES,
        final_top_k: int = settings.FINAL_TOP_K,
        min_rerank_score: float = settings.MIN_RERANK_SCORE,
    ):
        self.qdrant_index = qdrant_index
        self.bm25_index = bm25_index
        self.reranker = reranker
        self.top_dense_k = top_dense_k
        self.top_bm25_k = top_bm25_k
        self.rrf_k = rrf_k
        self.rerank_candidates = rerank_candidates
        self.final_top_k = final_top_k
        self.min_rerank_score = min_rerank_score

        # In-memory query result cache with 10-minute TTL
        self._cache: Dict[str, Tuple[float, RetrievalResult]] = {}

    def _cache_key(self, query: str, collection_id: str, mode: str, top_k: int, overrides: Optional[dict] = None) -> str:
        ov = str(sorted(overrides.items())) if overrides else ""
        return f"{query.strip()}|{collection_id}|{mode}|{top_k}|{ov}"

    def _resolve_chunks(self, cids: List[str], chunk_map: Dict[str, Chunk]):
        missing = [cid for cid in cids if cid not in chunk_map]
        if not missing:
            return

        # 1. First check SQLite persistent chunk store
        from app.indexing.chunk_store import chunk_store
        stored = chunk_store.get_chunks(missing)
        for cid, c in stored.items():
            chunk_map[cid] = c

        still_missing = [cid for cid in missing if cid not in chunk_map]
        if still_missing:
            try:
                point_ids = [self.qdrant_index._to_uuid(cid) for cid in still_missing]
                points = self.qdrant_index.client.retrieve(
                    collection_name=self.qdrant_index.collection_name,
                    ids=point_ids,
                    with_payload=True,
                    with_vectors=False,
                )
                for p in points:
                    if p.payload:
                        c = Chunk(**p.payload)
                        chunk_map[c.chunk_id] = c
            except Exception:
                pass

    async def retrieve(
        self,
        query: str,
        collection_id: str,
        mode: str = "rerank",
        top_k: Optional[int] = None,
        source_types: Optional[List[str]] = None,
        overrides: Optional[dict] = None,
    ) -> RetrievalResult:
        """
        Execute full retrieval pipeline with concurrent stages, intent-aware RRF weights,
        optional HyDE, 1-hop dependency expansion, and context compression.
        """
        limit_k = top_k or self.final_top_k
        cache_k = self._cache_key(query, collection_id, mode, limit_k, overrides)

        # Check cache (10 min TTL = 600s)
        now = time.time()
        if cache_k in self._cache:
            ts, cached_res = self._cache[cache_k]
            if now - ts < 600:
                return cached_res

        start_total = time.perf_counter()
        trace = RetrievalTrace(query=query, collection_id=collection_id, mode=mode)
        chunk_map: Dict[str, Chunk] = {}

        # 0. Intent Classification for Adaptive RRF Weights (§3)
        from app.retrieval.intent_classifier import classify_query_intent
        intent = classify_query_intent(query)
        dense_weight = overrides.get("dense_weight", intent.dense_weight) if overrides else intent.dense_weight
        bm25_weight = overrides.get("bm25_weight", intent.bm25_weight) if overrides else intent.bm25_weight
        trace.dense_weight = dense_weight
        trace.bm25_weight = bm25_weight
        trace.intent_label = intent.label

        # 0b. Optional HyDE / Query Expansion (§3)
        enable_hyde = overrides.get("enable_hyde", False) if overrides else False
        search_queries = [query]
        if enable_hyde:
            from app.retrieval.hyde import query_expander
            expansions = await query_expander.expand_query(query, generate_hypothetical=True)
            if len(expansions) > 1:
                search_queries = expansions
                trace.hyde_applied = True

        # Stage 1 & 2: Concurrent Dense and BM25 retrieval
        async def fetch_dense():
            t0 = time.perf_counter()
            combined_dense: List[Tuple[Chunk, float, int]] = []
            seen_cids = set()
            for q in search_queries:
                res = await asyncio.to_thread(
                    self.qdrant_index.search,
                    collection_id=collection_id,
                    query=q,
                    top_k=self.top_dense_k,
                    source_types=source_types,
                )
                for chunk, score, rank in res:
                    if chunk.chunk_id not in seen_cids:
                        seen_cids.add(chunk.chunk_id)
                        combined_dense.append((chunk, score, rank))
            elapsed = (time.perf_counter() - t0) * 1000.0
            return combined_dense, elapsed

        async def fetch_bm25():
            t0 = time.perf_counter()
            combined_bm25: List[Tuple[str, float, int]] = []
            seen_cids = set()
            for q in search_queries:
                res = await asyncio.to_thread(
                    self.bm25_index.query,
                    collection_id=collection_id,
                    query=q,
                    top_k=self.top_bm25_k,
                )
                for cid, score, rank in res:
                    if cid not in seen_cids:
                        seen_cids.add(cid)
                        combined_bm25.append((cid, score, rank))
            elapsed = (time.perf_counter() - t0) * 1000.0
            return combined_bm25, elapsed

        # Execute only what's required by mode
        dense_results: List[Tuple[Chunk, float, int]] = []
        bm25_results: List[Tuple[str, float, int]] = []

        if mode in ("dense", "hybrid", "rrf", "rerank"):
            (dense_results, trace.dense_ms), (bm25_results, trace.bm25_ms) = await asyncio.gather(
                fetch_dense(),
                fetch_bm25(),
            )
        elif mode == "bm25":
            bm25_results, trace.bm25_ms = await fetch_bm25()

        trace.dense_count = len(dense_results)
        trace.bm25_count = len(bm25_results)

        for chunk, _, _ in dense_results:
            chunk_map[chunk.chunk_id] = chunk

        # Early exit for dense-only mode
        if mode == "dense":
            final_cands = [
                Candidate(
                    chunk_id=c.chunk_id,
                    chunk=c,
                    dense_rank=rank,
                    dense_score=score,
                )
                for c, score, rank in dense_results[:limit_k]
            ]
            trace.final_count = len(final_cands)
            trace.total_ms = (time.perf_counter() - start_total) * 1000.0
            res = RetrievalResult(candidates=final_cands, trace=trace)
            self._cache[cache_k] = (now, res)
            return res

        # Early exit for bm25-only mode
        if mode == "bm25":
            cids = [cid for cid, _, _ in bm25_results[:limit_k]]
            self._resolve_chunks(cids, chunk_map)
            final_cands = []
            for cid, score, rank in bm25_results[:limit_k]:
                chunk = chunk_map.get(cid)
                if chunk:
                    final_cands.append(
                        Candidate(
                            chunk_id=cid,
                            chunk=chunk,
                            bm25_rank=rank,
                            bm25_score=score,
                        )
                    )
            trace.final_count = len(final_cands)
            trace.total_ms = (time.perf_counter() - start_total) * 1000.0
            res = RetrievalResult(candidates=final_cands, trace=trace)
            self._cache[cache_k] = (now, res)
            return res

        # Stage 3: Weighted RRF deduplication & fusion
        t_rrf = time.perf_counter()
        bm25_cids = [cid for cid, _, _ in bm25_results]
        self._resolve_chunks(bm25_cids, chunk_map)
        rrf_candidates = compute_rrf(
            dense_results=dense_results,
            bm25_results=bm25_results,
            chunk_map=chunk_map,
            k=self.rrf_k,
            dense_weight=dense_weight,
            bm25_weight=bm25_weight,
        )
        trace.rrf_ms = (time.perf_counter() - t_rrf) * 1000.0
        trace.rrf_unique_count = len(rrf_candidates)

        if mode in ("rrf", "hybrid"):
            final_cands = rrf_candidates[:limit_k]
            trace.final_count = len(final_cands)
            trace.total_ms = (time.perf_counter() - start_total) * 1000.0
            res = RetrievalResult(candidates=final_cands, trace=trace)
            self._cache[cache_k] = (now, res)
            return res

        # Stage 4: Cross-Encoder Reranking
        cands_to_rerank = rrf_candidates[: self.rerank_candidates]
        trace.rerank_candidate_count = len(cands_to_rerank)

        if not cands_to_rerank:
            trace.insufficient_evidence = True
            trace.total_ms = (time.perf_counter() - start_total) * 1000.0
            res = RetrievalResult(candidates=[], trace=trace)
            return res

        t_rerank = time.perf_counter()
        texts = [c.chunk.embed_text for c in cands_to_rerank]
        rerank_scores = await asyncio.to_thread(
            self.reranker.rerank,
            query=query,
            texts=texts,
        )
        trace.rerank_ms = (time.perf_counter() - t_rerank) * 1000.0

        for cand, score in zip(cands_to_rerank, rerank_scores):
            cand.rerank_score = score

        # Sort descending by rerank score, filter below MIN_RERANK_SCORE
        sorted_reranked = sorted(cands_to_rerank, key=lambda c: -(c.rerank_score or 0.0))
        filtered = [c for c in sorted_reranked if (c.rerank_score or 0.0) >= self.min_rerank_score]

        final_cands = filtered[:limit_k]

        # Stage 5: 1-hop Dependency Graph Expansion (§2, §3)
        from app.indexing.dependency_graph import dependency_graph_store
        top_chunks_for_dep = [c.chunk for c in final_cands]
        expanded_chunks = dependency_graph_store.expand_hits(
            top_chunks=top_chunks_for_dep,
            all_candidate_chunks=chunk_map,
            collection_id=collection_id,
            max_hops=1,
            max_expanded=2,
        )
        if expanded_chunks:
            trace.dependency_expanded_count = len(expanded_chunks)
            for exp_c in expanded_chunks:
                final_cands.append(
                    Candidate(
                        chunk_id=exp_c.chunk_id,
                        chunk=exp_c,
                        rank_badge="DEP#1",
                        rrf_score=0.01,
                    )
                )

        # Stage 6: Context Compression & Token Budget Enforcement (§3)
        from app.retrieval.compression import compress_candidates
        num_ctx = overrides.get("num_ctx", 4096) if overrides else 4096
        token_budget = max(1024, int(num_ctx * 0.5))
        comp_res = compress_candidates(final_cands, query=query, max_token_budget=token_budget)
        final_cands = comp_res.compressed_candidates
        trace.tokens_before = comp_res.tokens_before
        trace.tokens_after = comp_res.tokens_after
        trace.final_count = len(final_cands)

        if not final_cands:
            trace.insufficient_evidence = True

        trace.total_ms = (time.perf_counter() - start_total) * 1000.0
        result = RetrievalResult(candidates=final_cands, trace=trace)
        self._cache[cache_k] = (now, result)
        return result
