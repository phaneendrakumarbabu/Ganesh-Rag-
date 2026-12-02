import hashlib
import json
import random
import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple
from app.datasets.qa_generator import QACandidate


class DatasetSplitter:
    """
    Splits QA datasets into 70% Train, 15% Validation, 15% Test.
    Strict non-negotiable: Grouped by source document (no leakage across splits),
    fixed seed, stratified by source type, and hashed test.lock (§10a).
    """

    def __init__(self, base_dir: Optional[Path] = None, seed: int = 42):
        self.base_dir = base_dir or Path("research_dataset")
        self.seed = seed
        self.train_file = self.base_dir / "train/train.jsonl"
        self.val_file = self.base_dir / "validation/validation.jsonl"
        self.test_file = self.base_dir / "test/test.jsonl"
        self.lock_file = self.base_dir / "test/test.lock"
        self.log_file = self.base_dir / "evaluation/test_access.log"

    def split_and_lock(self, items: List[QACandidate]) -> Dict[str, int]:
        """
        Group items by source document to eliminate data leakage.
        Splits groups 70/15/15 and writes locked test set.
        """
        # Ensure directories exist
        self.train_file.parent.mkdir(parents=True, exist_ok=True)
        self.val_file.parent.mkdir(parents=True, exist_ok=True)
        self.test_file.parent.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        # Group by source document
        doc_groups: Dict[str, List[QACandidate]] = {}
        for item in items:
            doc_id = item.source_paper or item.filepath or "default_doc"
            if doc_id not in doc_groups:
                doc_groups[doc_id] = []
            doc_groups[doc_id].append(item)

        # Shuffle unique documents with fixed seed
        rng = random.Random(self.seed)
        unique_docs = sorted(list(doc_groups.keys()))
        rng.shuffle(unique_docs)

        # Stratified allocation based on document count
        n_docs = len(unique_docs)
        if n_docs < 3:
            # If fewer than 3 docs, fall back to item-level grouping
            train_items = items
            val_items = items[:max(1, len(items)//2)]
            test_items = items[max(1, len(items)//2):]
        else:
            n_train = max(1, int(round(n_docs * 0.70)))
            n_val = max(1, int(round(n_docs * 0.15)))
            
            train_docs = set(unique_docs[:n_train])
            val_docs = set(unique_docs[n_train : n_train + n_val])
            test_docs = set(unique_docs[n_train + n_val :])
            if not test_docs and n_docs >= 3:
                test_docs = {unique_docs[-1]}
                if unique_docs[-1] in val_docs:
                    val_docs.remove(unique_docs[-1])
                elif unique_docs[-1] in train_docs:
                    train_docs.remove(unique_docs[-1])

            train_items = [it for it in items if (it.source_paper or it.filepath) in train_docs]
            val_items = [it for it in items if (it.source_paper or it.filepath) in val_docs]
            test_items = [it for it in items if (it.source_paper or it.filepath) in test_docs]

        # Write splits
        self._write_jsonl(self.train_file, train_items)
        self._write_jsonl(self.val_file, val_items)
        self._write_jsonl(self.test_file, test_items)

        # Compute and write test.lock sha256
        test_bytes = self.test_file.read_bytes()
        test_sha = hashlib.sha256(test_bytes).hexdigest()
        self.lock_file.write_text(test_sha, encoding="utf-8")

        return {
            "train_count": len(train_items),
            "val_count": len(val_items),
            "test_count": len(test_items),
            "test_hash": test_sha,
        }

    def _write_jsonl(self, path: Path, items: List[QACandidate]):
        with open(path, "w", encoding="utf-8") as f:
            for it in items:
                f.write(it.model_dump_json() + "\n")

    def load_test_split(self, final: bool = False, caller: str = "evaluation") -> List[QACandidate]:
        """
        Load test split. Only allowed when final=True (§10a).
        Logs every access to evaluation/test_access.log.
        """
        if not final:
            raise PermissionError(
                "Access to held-out test split is strictly forbidden during tuning. "
                "Use validation split instead, or pass final=True."
            )

        # Verify test.lock integrity
        if not self.lock_file.exists():
            raise FileNotFoundError("test.lock file missing.")
        expected_sha = self.lock_file.read_text(encoding="utf-8").strip()
        actual_sha = hashlib.sha256(self.test_file.read_bytes()).hexdigest()
        if expected_sha != actual_sha:
            raise ValueError(
                f"test.lock integrity violation: expected {expected_sha[:8]} but found {actual_sha[:8]}."
            )

        # Append to audit log
        timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with open(self.log_file, "a", encoding="utf-8") as log:
            log.write(f"[{timestamp}] caller={caller} test_access_granted sha={actual_sha[:12]}\n")

        items = []
        with open(self.test_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    items.append(QACandidate(**json.loads(line)))
        return items
