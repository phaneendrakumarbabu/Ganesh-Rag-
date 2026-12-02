import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.config import settings
from app.generation.llm import OpenAICompatibleLLM
from app.generation.prompts import assemble_context_prompt, SYSTEM_PROMPT

logger = logging.getLogger("rag_assistant.arena")

router = APIRouter(prefix="/query/arena", tags=["Arena Mode"])

VOTES_PATH = Path("data/arena_votes.json")


def _load_votes() -> List[Dict[str, Any]]:
    VOTES_PATH.parent.mkdir(parents=True, exist_ok=True)
    if VOTES_PATH.exists():
        try:
            with open(VOTES_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Error loading arena votes: {e}")
    return []


def _save_vote(vote: Dict[str, Any]) -> None:
    votes = _load_votes()
    votes.append(vote)
    VOTES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(VOTES_PATH, "w", encoding="utf-8") as f:
        json.dump(votes, f, indent=2)


class ArenaQueryRequest(BaseModel):
    query: str
    collection_id: str = "default"
    model_a: str
    model_b: str
    mode: str = "hybrid"
    top_k: int = 5
    num_ctx: int = 4096


class ArenaModelResult(BaseModel):
    model: str
    answer: str
    ttft_ms: float
    total_ms: float
    token_count: int
    tokens_per_sec: float
    citations_count: int


class ArenaQueryResponse(BaseModel):
    query: str
    contexts: List[Dict[str, Any]]
    result_a: ArenaModelResult
    result_b: ArenaModelResult


class ArenaVoteRequest(BaseModel):
    query: str
    model_a: str
    model_b: str
    winner: str  # "model_a" | "model_b" | "tie"
    comment: Optional[str] = None


async def _run_model_generation(
    model_name: str,
    messages: List[Dict[str, str]],
    num_ctx: int = 4096,
) -> ArenaModelResult:
    """Generate answer with a specific model and record exact TTFT, speed, tokens."""
    llm = OpenAICompatibleLLM(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        model=model_name,
        num_ctx=num_ctx,
    )

    start_time = time.perf_counter()
    ttft_recorded = False
    ttft_ms = 0.0
    tokens: List[str] = []

    try:
        async for token in llm.stream(messages, temperature=0.2, num_ctx=num_ctx):
            if not ttft_recorded:
                ttft_ms = (time.perf_counter() - start_time) * 1000.0
                ttft_recorded = True
            tokens.append(token)
    except Exception as e:
        logger.error(f"Error during arena generation for {model_name}: {e}")
        tokens.append(f"\n[Generation error: {str(e)}]")

    total_time = time.perf_counter() - start_time
    total_ms = total_time * 1000.0
    full_text = "".join(tokens)
    token_count = max(len(tokens), 1)
    tokens_per_sec = round(token_count / max(total_time, 0.001), 2)
    citations_count = len(re.findall(r"\[Source:\s*[^\]]+\]", full_text))

    return ArenaModelResult(
        model=model_name,
        answer=full_text,
        ttft_ms=round(ttft_ms, 2),
        total_ms=round(total_ms, 2),
        token_count=token_count,
        tokens_per_sec=tokens_per_sec,
        citations_count=citations_count,
    )


from app.api.query import get_retrieval_pipeline


@router.post("", response_model=ArenaQueryResponse)
async def run_arena_query(req: ArenaQueryRequest) -> ArenaQueryResponse:
    """
    Run identical query with shared retrieved context across two models concurrently.
    Measures speed, TTFT, citation accuracy, and response text.
    """
    pipeline = get_retrieval_pipeline()

    # Retrieve ONCE for both models
    retrieval_res = await pipeline.retrieve(
        query=req.query,
        collection_id=req.collection_id,
        mode=req.mode,
        top_k=req.top_k,
    )

    candidates = getattr(retrieval_res, "candidates", [])
    context_text = assemble_context_prompt(candidates)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"CONTEXT BLOCKS:\n\n{context_text}\n\nQUESTION: {req.query}",
        },
    ]

    # Concurrent generation
    result_a, result_b = await asyncio.gather(
        _run_model_generation(req.model_a, messages, req.num_ctx),
        _run_model_generation(req.model_b, messages, req.num_ctx),
    )

    # Format context summaries
    contexts_summary = [
        {
            "chunk_id": getattr(c.chunk, "chunk_id", str(idx)),
            "content": getattr(c.chunk, "content", ""),
            "filepath": getattr(c.chunk, "filepath", None),
            "filename": getattr(c.chunk, "filename", None),
            "rerank_score": getattr(c, "rerank_score", 0.0),
        }
        for idx, c in enumerate(candidates)
    ]

    return ArenaQueryResponse(
        query=req.query,
        contexts=contexts_summary,
        result_a=result_a,
        result_b=result_b,
    )


@router.post("/vote")
async def record_arena_vote(req: ArenaVoteRequest) -> Dict[str, Any]:
    """Persist preference vote for model evaluation analytics."""
    if req.winner not in ("model_a", "model_b", "tie"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Winner must be 'model_a', 'model_b', or 'tie'.",
        )

    vote_data = {
        "timestamp": time.time(),
        "query": req.query,
        "model_a": req.model_a,
        "model_b": req.model_b,
        "winner": req.winner,
        "winning_model": req.model_a if req.winner == "model_a" else (req.model_b if req.winner == "model_b" else "tie"),
        "comment": req.comment,
    }
    _save_vote(vote_data)
    return {"status": "success", "message": "Vote recorded successfully."}


@router.get("/votes")
async def get_arena_votes() -> Dict[str, Any]:
    """Get all historical arena votes and win rate statistics."""
    votes = _load_votes()
    stats: Dict[str, Dict[str, int]] = {}

    for v in votes:
        ma = v.get("model_a", "unknown")
        mb = v.get("model_b", "unknown")
        winner = v.get("winner")

        for m in (ma, mb):
            if m not in stats:
                stats[m] = {"wins": 0, "losses": 0, "ties": 0, "total": 0}

        stats[ma]["total"] += 1
        stats[mb]["total"] += 1

        if winner == "model_a":
            stats[ma]["wins"] += 1
            stats[mb]["losses"] += 1
        elif winner == "model_b":
            stats[mb]["wins"] += 1
            stats[ma]["losses"] += 1
        else:
            stats[ma]["ties"] += 1
            stats[mb]["ties"] += 1

    return {"total_votes": len(votes), "model_stats": stats, "recent_votes": votes[-20:]}
