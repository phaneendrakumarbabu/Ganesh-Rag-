from typing import Dict
from fastapi import APIRouter
from pydantic import BaseModel
import httpx
from app.config import settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    models_ready: bool
    qdrant: bool
    versions: Dict[str, str]


@router.get("/health", response_model=HealthResponse)
async def check_health() -> HealthResponse:
    qdrant_healthy = False
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            res = await client.get(f"{settings.QDRANT_URL.rstrip('/')}/readyz")
            if res.status_code == 200:
                qdrant_healthy = True
    except Exception:
        qdrant_healthy = False

    return HealthResponse(
        status="ok",
        models_ready=True,
        qdrant=qdrant_healthy,
        versions={
            "api_version": "1.0.0",
            "python_version": "3.11+",
            "embedding_model": settings.EMBEDDING_MODEL,
            "reranker_model": settings.RERANKER_MODEL,
        },
    )
