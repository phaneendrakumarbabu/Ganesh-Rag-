import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.api.health import router as health_router
from app.api.query import router as query_router
from app.api.ingest import router as ingest_router
from app.api.evaluation import router as evaluation_router
from app.api.models import router as models_router
from app.api.templates import router as templates_router
from app.api.arena import router as arena_router
from app.api.sessions import router as sessions_router
from app.models.errors import ProblemDetails

logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
logger = logging.getLogger("rag_assistant")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting RAG Technical Documentation & Research Assistant API...")
    logger.info(f"Loaded config: Embedding={settings.EMBEDDING_MODEL}, Reranker={settings.RERANKER_MODEL}")
    yield
    logger.info("Shutting down RAG API...")


app = FastAPI(
    title="RAG-Powered Technical Documentation & Research Assistant",
    description="AST-aware hybrid retrieval · research-paper knowledge base · grounded generation · verifiable citations",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    problem = ProblemDetails(
        type="https://tools.ietf.org/html/rfc7807",
        title="Internal Server Error",
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=str(exc) if settings.DEBUG_TRACE else "An unexpected error occurred processing the request.",
        instance=str(request.url.path),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=problem.model_dump(exclude_none=True),
        media_type="application/problem+json",
    )


app.include_router(health_router)
app.include_router(health_router, prefix="/api")
app.include_router(query_router, prefix="/api")
app.include_router(ingest_router, prefix="/api")
app.include_router(evaluation_router, prefix="/api")
app.include_router(models_router, prefix="/api")
app.include_router(templates_router, prefix="/api")
app.include_router(arena_router, prefix="/api")
app.include_router(sessions_router, prefix="/api")


@app.get("/")
async def root():
    return {
        "service": "RAG-Powered Technical Documentation & Research Assistant API",
        "health": "/api/health",
        "docs": "/docs",
    }
