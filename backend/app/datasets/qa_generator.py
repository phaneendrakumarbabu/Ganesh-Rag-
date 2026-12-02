import uuid
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from app.models.chunk import Chunk
from app.generation.prompts import format_source_tag


class QACandidate(BaseModel):
    id: str = Field(default_factory=lambda: f"qa_{uuid.uuid4().hex[:8]}")
    question: str
    ground_truth: str
    source_type: str
    source_paper: Optional[str] = None
    filepath: Optional[str] = None
    page: Optional[int] = None
    section: Optional[str] = None
    expected_sources: List[str]
    reviewed: bool = False
    status: str = "pending"  # pending, accepted, edited, rejected


class QAGenerator:
    """Generates candidate QA pairs grounded in chunk text (§10a)."""

    def generate_candidate_from_chunk(self, chunk: Chunk) -> QACandidate:
        source_tag = format_source_tag(chunk)

        if chunk.source_type == "research_paper":
            question = f"What methodology or findings are presented regarding {chunk.section or 'the research'} in {chunk.title}?"
            # Extract first two sentences as factual ground truth
            sentences = [s.strip() for s in chunk.content.split(".") if len(s.strip()) > 10]
            ground_truth = ". ".join(sentences[:2]) + "." if sentences else chunk.content[:200]

            return QACandidate(
                question=question,
                ground_truth=ground_truth,
                source_type="research_paper",
                source_paper=chunk.paper_id or chunk.filename,
                page=chunk.page_number,
                section=chunk.section,
                expected_sources=[source_tag],
            )
        else:
            sym = chunk.symbol_name or chunk.filepath or "function"
            question = f"How is {sym} implemented and what are its parameters or return types?"
            sentences = [s.strip() for s in chunk.content.splitlines() if s.strip()]
            ground_truth = "\n".join(sentences[:3])

            return QACandidate(
                question=question,
                ground_truth=ground_truth,
                source_type="code",
                filepath=chunk.filepath or chunk.filename,
                expected_sources=[source_tag],
            )
