import io
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.generation.citations import extract_all_citations, validate_citation

client = TestClient(app)


def test_demo_a_codebase_qa_e2e():
    """
    Demo A (§18):
    Upload sample-project.zip -> detect Python/TS/Markdown/OpenAPI ->
    Query "Where is JWT authentication implemented?" ->
    Answer cites [Source: src/auth/service.py#L20-L57] ->
    Click opens exact highlighted lines.
    """
    zip_path = Path("sample-project.zip")
    assert zip_path.exists(), "sample-project.zip must exist"

    with open(zip_path, "rb") as f:
        res = client.post(
            "/api/ingest",
            files={"file": ("sample-project.zip", f, "application/zip")},
            data={"collection_id": "demo_a_repo"},
        )
    assert res.status_code == 200, f"Ingest failed: {res.text}"
    job = res.json()
    assert job["total_chunks"] > 0
    assert job["collection_id"] == "demo_a_repo"

    # Query AST-grounded question
    query_payload = {
        "query": "Where is JWT authentication implemented?",
        "collection_id": "demo_a_repo",
        "mode": "hybrid",
        "top_k": 5,
    }
    query_res = client.post("/api/query", json=query_payload)
    assert query_res.status_code == 200
    events_text = query_res.text
    assert "event: token" in events_text
    assert "event: citation" in events_text
    assert "event: done" in events_text

    # Extract verified citations
    citations = extract_all_citations(events_text)
    assert len(citations) > 0, "Expected at least one grounded citation"

    # Verify citation target includes src/auth/service.py
    found_auth_citation = any("src/auth/service.py" in c.raw_tag for c in citations)
    assert found_auth_citation, f"Expected citation to src/auth/service.py, got: {citations}"


def test_demo_b_research_papers_qa_e2e():
    """
    Demo B (§18):
    Upload 3+ PDFs ->
    Query "What limitations of dense retrieval are discussed in the indexed papers?" ->
    Answer cites [Source: paper_003.pdf#Page=4, Section=Related Work] (or paper_002.pdf) ->
    Click opens paper/page/passage.
    """
    papers_dir = Path("research_dataset/papers")
    pdf_files = list(papers_dir.glob("paper_*.pdf"))
    assert len(pdf_files) >= 3, f"Expected >= 3 PDFs, found {len(pdf_files)}"

    for pdf in pdf_files:
        with open(pdf, "rb") as f:
            res = client.post(
                "/api/ingest/paper",
                files={"file": (pdf.name, f, "application/pdf")},
                data={"collection_id": "demo_b_papers"},
            )
            assert res.status_code == 200, f"Paper ingest failed: {res.text}"

    # Query paper question
    query_payload = {
        "query": "What limitations of dense retrieval are discussed in the indexed papers?",
        "collection_id": "demo_b_papers",
        "mode": "hybrid",
        "top_k": 5,
    }
    query_res = client.post("/api/query", json=query_payload)
    assert query_res.status_code == 200
    events_text = query_res.text
    assert "event: token" in events_text
    assert "event: done" in events_text

    citations = extract_all_citations(events_text)
    assert len(citations) > 0, "Expected grounded citation in research paper QA"
    found_paper_citation = any(".pdf" in c.raw_tag and "Page=" in c.raw_tag for c in citations)
    assert found_paper_citation, f"Expected citation with page and section, got: {citations}"
