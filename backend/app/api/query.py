from typing import List, Optional
from fastapi import APIRouter, Depends, Query as QueryParam
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from qdrant_client import QdrantClient
from app.api.deps import Principal, get_principal
from app.indexing.qdrant import QdrantIndex
from app.indexing.bm25 import BM25Index
from app.indexing.embeddings import FakeEmbedder
from app.retrieval.reranker import FakeReranker, BGEReranker
from app.retrieval.pipeline import RetrievalPipeline, RetrievalResult
from app.generation.llm import FakeLLM, OpenAICompatibleLLM
from app.generation.streaming import GenerationCoordinator
from app.config import settings

router = APIRouter(tags=["Retrieval & Generation"])

# Shared pipeline instances (can be swapped in tests via dependency overrides)
_shared_pipeline: Optional[RetrievalPipeline] = None
_shared_coordinator: Optional[GenerationCoordinator] = None


def get_retrieval_pipeline() -> RetrievalPipeline:
    global _shared_pipeline
    if _shared_pipeline is None:
        try:
            client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY or None,
                timeout=1.0,
            )
            # Test connection
            client.get_collections()
        except Exception:
            client = QdrantClient(":memory:")

        embedder = FakeEmbedder()
        q_index = QdrantIndex(client=client, embedder=embedder)
        bm25_index = BM25Index()
        reranker = FakeReranker()

        # Hydrate in-memory Qdrant index with persistent chunks
        try:
            from app.indexing.chunk_store import chunk_store
            persisted = chunk_store.get_all_chunks()
            if persisted:
                by_col: Dict[str, list] = {}
                for ch in persisted:
                    by_col.setdefault(ch.collection_id, []).append(ch)
                for cid, ch_list in by_col.items():
                    q_index.upsert_chunks(cid, ch_list)
        except Exception:
            pass

        _shared_pipeline = RetrievalPipeline(
            qdrant_index=q_index,
            bm25_index=bm25_index,
            reranker=reranker,
        )
    return _shared_pipeline


def get_generation_coordinator() -> GenerationCoordinator:
    global _shared_coordinator
    if _shared_coordinator is None:
        llm = (
            FakeLLM()
            if settings.LLM_PROVIDER == "fake" or (not settings.LLM_API_KEY and settings.LLM_PROVIDER not in ("ollama", "local"))
            else OpenAICompatibleLLM()
        )
        _shared_coordinator = GenerationCoordinator(llm)
    return _shared_coordinator


class QueryRequest(BaseModel):
    query: str
    collection_id: Optional[str] = None
    repository_id: Optional[str] = None
    top_k: int = 5
    source_types: Optional[List[str]] = None
    mode: str = "rerank"
    overrides: Optional[dict] = None


@router.post("/query")
async def execute_query_sse(
    req: QueryRequest,
    principal: Principal = Depends(get_principal),
    pipeline: RetrievalPipeline = Depends(get_retrieval_pipeline),
    coordinator: GenerationCoordinator = Depends(get_generation_coordinator),
):
    """
    POST /api/query: Grounded generative retrieval streaming via SSE (§8, §9).
    """
    target_collection = req.collection_id or req.repository_id or "default"

    retrieval_result = await pipeline.retrieve(
        query=req.query,
        collection_id=target_collection,
        mode=req.mode,
        top_k=req.top_k,
        source_types=req.source_types,
        overrides=req.overrides,
    )

    async def event_generator():
        async for sse_chunk in coordinator.stream_generation(
            query=req.query,
            retrieval_result=retrieval_result,
        ):
            yield sse_chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/search", response_model=RetrievalResult)
async def search_retrieval(
    q: str = QueryParam(..., description="Search query string"),
    collection_id: str = QueryParam("default", description="Tenant collection ID"),
    mode: str = QueryParam("rerank", description="Retrieval mode: dense, bm25, hybrid, rrf, rerank"),
    top_k: int = QueryParam(5, description="Number of results to return"),
    pipeline: RetrievalPipeline = Depends(get_retrieval_pipeline),
):
    """
    GET /api/search: Non-generative retrieval (§9).
    """
    return await pipeline.retrieve(
        query=q,
        collection_id=collection_id,
        mode=mode,
        top_k=top_k,
    )
