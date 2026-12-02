import json
from pathlib import Path
from typing import List, Optional
from app.datasets.qa_generator import QACandidate


class DatasetValidator:
    """
    Manages human review flow (Accept/Edit/Reject) for candidate QA pairs (§10a).
    Guarantees that unverified LLM output is never treated as ground truth.
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or Path("research_dataset/qa")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.verified_file = self.storage_dir / "verified_qa.jsonl"

    def review_candidate(
        self,
        candidate: QACandidate,
        action: str,  # 'accept' | 'edit' | 'reject'
        edited_question: Optional[str] = None,
        edited_ground_truth: Optional[str] = None,
        edited_sources: Optional[List[str]] = None,
    ) -> Optional[QACandidate]:
        """
        Process human review action.
        Only 'accept' or 'edit' will yield a verified record.
        """
        candidate.reviewed = True

        if action == "reject":
            candidate.status = "rejected"
            return None

        elif action == "edit":
            candidate.status = "edited"
            if edited_question:
                candidate.question = edited_question
            if edited_ground_truth:
                candidate.ground_truth = edited_ground_truth
            if edited_sources is not None:
                candidate.expected_sources = edited_sources

        elif action == "accept":
            candidate.status = "accepted"

        else:
            raise ValueError(f"Invalid review action: {action}. Expected 'accept', 'edit', or 'reject'.")

        self._append_to_verified(candidate)
        return candidate

    def _append_to_verified(self, candidate: QACandidate):
        with open(self.verified_file, "a", encoding="utf-8") as f:
            f.write(candidate.model_dump_json() + "\n")

    def load_verified_qa(self) -> List[QACandidate]:
        if not self.verified_file.exists():
            return []
        items = []
        with open(self.verified_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    items.append(QACandidate(**json.loads(line)))
        return items
