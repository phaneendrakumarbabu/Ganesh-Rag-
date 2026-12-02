from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core Service URLs
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""

    # Embedding & Reranking Models
    EMBEDDING_MODEL: str = "BAAI/bge-large-en-v1.5"
    RERANKER_MODEL: str = "BAAI/bge-reranker-large"

    # Generation LLM Provider (Free local Ollama by default)
    LLM_PROVIDER: str = "ollama"
    LLM_MODEL: str = "llama3.2:latest"
    LLM_API_KEY: str = "ollama"
    LLM_BASE_URL: str = "http://localhost:11434/v1"

    # Evaluation LLM Provider (prefer judge != generator)
    EVAL_LLM_PROVIDER: str = "openai"
    EVAL_LLM_MODEL: str = "gpt-4o"
    EVAL_LLM_API_KEY: str = ""
    EVAL_LLM_BASE_URL: str = "https://api.openai.com/v1"

    # Retrieval Hyperparameters
    TOP_DENSE_K: int = 50
    TOP_BM25_K: int = 50
    RRF_K: int = 60
    FINAL_TOP_K: int = 5
    RERANK_CANDIDATES: int = 40
    MIN_RERANK_SCORE: float = 0.0
    CONTEXT_TOKEN_BUDGET: int = 3500

    # Ingestion & Upload Security Limits
    MAX_UPLOAD_SIZE_MB: int = 100
    MAX_PDF_PAGES: int = 300
    MAX_ARCHIVE_FILES: int = 5000
    MAX_ARCHIVE_RATIO: int = 100

    # Server Configuration
    CORS_ORIGINS: Union[List[str], str] = "http://localhost:3000,http://localhost:5173"
    LOG_LEVEL: str = "info"
    DEBUG_TRACE: bool = False
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return ["*"]


settings = Settings()
