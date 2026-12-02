from typing import Optional
from pydantic import BaseModel
from app.models.chunk import Chunk


class Candidate(BaseModel):
    chunk_id: str
    chunk: Chunk
    dense_rank: Optional[int] = None
    bm25_rank: Optional[int] = None
    dense_score: Optional[float] = None
    bm25_score: Optional[float] = None
    rrf_score: float = 0.0
    rerank_score: Optional[float] = None

    @property
    def rank_badge(self) -> str:
        """Formatted provenance rank badge, e.g. 'D#1 B#3'."""
        parts = []
        if self.dense_rank is not None:
            parts.append(f"D#{self.dense_rank}")
        if self.bm25_rank is not None:
            parts.append(f"B#{self.bm25_rank}")
        return " ".join(parts) if parts else "N/A"
