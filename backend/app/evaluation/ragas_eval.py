import re
from typing import Dict, List, Optional
from pydantic import BaseModel
from app.generation.citations import extract_all_citations, validate_citation
from app.models.chunk import Chunk


class GenerationMetrics(BaseModel):
    faithfulness: float
    citation_accuracy: float
    total_citations: int
    invalid_citations: int
    answer_failures: int


class RagasAdapter:
    """
    Adapter evaluating generation grounding: Faithfulness and Citation Accuracy (§10b).
    """

    def evaluate_generation(
        self,
        question: str,
        answer: str,
        retrieved_chunks: List[Chunk],
    ) -> GenerationMetrics:
        """
        Evaluate generated answer for citation validity and context grounding.
        """
        # Refusal check
        if "could not find sufficient evidence" in answer.lower():
            return GenerationMetrics(
                faithfulness=1.0,
                citation_accuracy=1.0,
                total_citations=0,
                invalid_citations=0,
                answer_failures=0,
            )

        citations = extract_all_citations(answer)
        if not citations:
            # Answer made claims without any citations -> 0 citation accuracy
            return GenerationMetrics(
                faithfulness=0.0,
                citation_accuracy=0.0,
                total_citations=0,
                invalid_citations=0,
                answer_failures=1,
            )

        valid_count = 0
        invalid_count = 0

        for cit in citations:
            val = validate_citation(cit, retrieved_chunks)
            if val.is_valid:
                valid_count += 1
            else:
                invalid_count += 1

        total = len(citations)
        cit_acc = valid_count / total if total > 0 else 0.0

        # Faithfulness: fraction of claims backed by verified citations
        # If any invalid citations exist, penalize proportionally
        faithfulness = cit_acc

        return GenerationMetrics(
            faithfulness=round(faithfulness, 4),
            citation_accuracy=round(cit_acc, 4),
            total_citations=total,
            invalid_citations=invalid_count,
            answer_failures=1 if invalid_count > 0 else 0,
        )
