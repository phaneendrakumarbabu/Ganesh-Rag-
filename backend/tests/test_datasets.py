import hashlib
from pathlib import Path
import pytest
from app.datasets.qa_generator import QACandidate, QAGenerator
from app.datasets.validator import DatasetValidator
from app.datasets.splitter import DatasetSplitter
from app.datasets.loaders import load_qa_jsonl
from app.models.chunk import Chunk


def test_human_review_flow_verified_only(tmp_path: Path):
    validator = DatasetValidator(storage_dir=tmp_path / "qa")

    cand1 = QACandidate(
        question="What is auth?",
        ground_truth="Auth verifies identity.",
        source_type="code",
        filepath="src/auth.py",
        expected_sources=["[Source: src/auth.py#L1-L10]"],
    )
    cand2 = QACandidate(
        question="What is bad?",
        ground_truth="Bad is rejected.",
        source_type="code",
        filepath="src/bad.py",
        expected_sources=["[Source: src/bad.py#L1-L10]"],
    )
    cand3 = QACandidate(
        question="Old question?",
        ground_truth="Old answer.",
        source_type="code",
        filepath="src/edit.py",
        expected_sources=["[Source: src/edit.py#L1-L10]"],
    )

    # 1. Accept cand1
    accepted = validator.review_candidate(cand1, action="accept")
    assert accepted is not None
    assert accepted.status == "accepted"

    # 2. Reject cand2
    rejected = validator.review_candidate(cand2, action="reject")
    assert rejected is None
    assert cand2.status == "rejected"

    # 3. Edit cand3
    edited = validator.review_candidate(
        cand3,
        action="edit",
        edited_question="Updated question?",
        edited_ground_truth="Updated verified answer.",
    )
    assert edited is not None
    assert edited.status == "edited"
    assert edited.question == "Updated question?"

    # Check verified JSONL contains ONLY cand1 and cand3, NEVER cand2
    verified_items = validator.load_verified_qa()
    assert len(verified_items) == 2
    verified_ids = [it.id for it in verified_items]
    assert cand1.id in verified_ids
    assert cand3.id in verified_ids
    assert cand2.id not in verified_ids


def test_grouped_split_zero_leakage(tmp_path: Path):
    # Load seed items
    seed_file = Path("research_dataset/qa/seed_qa.jsonl")
    items = load_qa_jsonl(seed_file)
    assert len(items) >= 6

    splitter = DatasetSplitter(base_dir=tmp_path / "research_dataset", seed=42)
    stats = splitter.split_and_lock(items)

    assert stats["train_count"] > 0
    assert stats["val_count"] > 0
    assert stats["test_count"] > 0

    train_items = load_qa_jsonl(splitter.train_file)
    val_items = load_qa_jsonl(splitter.val_file)
    test_items = load_qa_jsonl(splitter.test_file)

    train_docs = {it.source_paper or it.filepath for it in train_items}
    val_docs = {it.source_paper or it.filepath for it in val_items}
    test_docs = {it.source_paper or it.filepath for it in test_items}

    # Non-negotiable test: zero document leakage across splits
    assert train_docs.isdisjoint(val_docs), f"Leakage between train and val: {train_docs & val_docs}"
    assert train_docs.isdisjoint(test_docs), f"Leakage between train and test: {train_docs & test_docs}"
    assert val_docs.isdisjoint(test_docs), f"Leakage between val and test: {val_docs & test_docs}"


def test_test_lock_integrity_and_access_audit(tmp_path: Path):
    seed_file = Path("research_dataset/qa/seed_qa.jsonl")
    items = load_qa_jsonl(seed_file)

    splitter = DatasetSplitter(base_dir=tmp_path / "research_dataset", seed=42)
    splitter.split_and_lock(items)

    # Access without final=True must raise PermissionError
    with pytest.raises(PermissionError, match="strictly forbidden during tuning"):
        splitter.load_test_split(final=False)

    # Access with final=True succeeds and appends to audit log
    test_set = splitter.load_test_split(final=True, caller="pytest_runner")
    assert len(test_set) > 0
    assert splitter.log_file.exists()
    log_content = splitter.log_file.read_text(encoding="utf-8")
    assert "test_access_granted" in log_content
    assert "pytest_runner" in log_content

    # Modifying test.jsonl triggers test.lock integrity violation
    with open(splitter.test_file, "a", encoding="utf-8") as f:
        f.write('{"tampered": true}\n')

    with pytest.raises(ValueError, match="test.lock integrity violation"):
        splitter.load_test_split(final=True)
