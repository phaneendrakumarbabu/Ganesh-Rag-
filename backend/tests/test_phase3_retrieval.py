import pytest
from app.indexing.bm25 import BM25Index
from app.indexing.qdrant import QdrantIndex
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate
from app.retrieval.compression import clean_chunk_content, compress_candidates
from app.retrieval.hyde import QueryExpander
from app.retrieval.intent_classifier import classify_query_intent
from app.retrieval.pipeline import RetrievalPipeline
from app.retrieval.reranker import Reranker
from app.retrieval.rrf import compute_rrf


def test_intent_classifier():
    # Code identifiers / error codes -> lexical heavy
    res1 = classify_query_intent("Where is `create_access_token` defined?")
    assert res1.label == "lexical_heavy"
    assert res1.bm25_weight > res1.dense_weight

    res2 = classify_query_intent("HTTP 404 NOT_FOUND error handling in api")
    assert res2.label == "lexical_heavy"
    assert res2.bm25_weight > res2.dense_weight

    # Conceptual query -> dense heavy
    res3 = classify_query_intent("Explain the architectural design and trade-offs of microservices")
    assert res3.label == "dense_heavy"
    assert res3.dense_weight > res3.bm25_weight

    # General balanced
    res4 = classify_query_intent("search query")
    assert res4.label == "balanced"
    assert res4.dense_weight == 0.5


def test_weighted_rrf():
    c1 = Chunk.create(source_type="code", collection_id="col1", content="code A", filepath="a.py")
    c2 = Chunk.create(source_type="code", collection_id="col1", content="code B", filepath="b.py")
    cmap = {c1.chunk_id: c1, c2.chunk_id: c2}

    dense_res = [(c1, 0.9, 1), (c2, 0.7, 2)]
    bm25_res = [(c2.chunk_id, 8.5, 1), (c1.chunk_id, 4.0, 2)]

    # Equal weights
    unweighted = compute_rrf(dense_res, bm25_res, cmap, k=60, dense_weight=1.0, bm25_weight=1.0)
    assert len(unweighted) == 2

    # Heavily lexical weighted -> c2 should score significantly higher
    lexical_weighted = compute_rrf(dense_res, bm25_res, cmap, k=60, dense_weight=0.1, bm25_weight=0.9)
    assert lexical_weighted[0].chunk_id == c2.chunk_id


def test_context_compression():
    raw_content = """// Copyright 2024 The Example Authors.
// Apache License, Version 2.0
// All rights reserved.

def execute_task():


    # Task logic
    return 42
"""
    cleaned = clean_chunk_content(raw_content)
    assert "Copyright" not in cleaned
    assert "Apache License" not in cleaned
    assert "def execute_task():" in cleaned

    c1 = Chunk.create(source_type="code", collection_id="col1", content=raw_content, filepath="a.py")
    c2 = Chunk.create(source_type="code", collection_id="col1", content=raw_content, filepath="a.py")  # duplicate

    cand1 = Candidate(chunk_id=c1.chunk_id, chunk=c1, rrf_score=0.03)
    cand2 = Candidate(chunk_id=c2.chunk_id, chunk=c2, rrf_score=0.02)

    comp = compress_candidates([cand1, cand2], query="execute_task", max_token_budget=100)
    # Cand2 should be deduplicated
    assert len(comp.compressed_candidates) == 1
    assert comp.tokens_after < comp.tokens_before


@pytest.mark.asyncio
async def test_query_expander_caching():
    expander = QueryExpander(llm_provider=None)
    res = await expander.expand_query("test query")
    assert res == ["test query"]
