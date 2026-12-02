import io
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

# Add backend directory to path
backend_path = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_path))

import pymupdf as fitz
from fastapi.testclient import TestClient
from app.main import app
from app.generation.citations import extract_all_citations
from app.api.query import get_retrieval_pipeline, get_generation_coordinator

client = TestClient(app)

def create_temporary_codebase_zip(output_zip: Path):
    """Creates a temporary repository ZIP containing Python, Markdown, and OpenAPI files."""
    gateway_py = '''"""Payment gateway processing module."""
import uuid
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("payments")

class PaymentGatewayError(Exception):
    """Raised when payment processing fails."""
    pass

def process_payment(amount_cents: int, currency: str, customer_id: str) -> Dict[str, Any]:
    """
    Process an incoming credit card payment.
    
    Args:
        amount_cents: Transaction amount in smallest currency unit.
        currency: 3-letter ISO currency code (e.g., USD, EUR).
        customer_id: Unique customer ID.
        
    Returns:
        Dict with transaction_id, status, and timestamp.
    """
    if amount_cents <= 0:
        raise ValueError("Transaction amount must be positive.")
    
    transaction_id = f"tx_{uuid.uuid4().hex[:12]}"
    logger.info(f"Processing payment {transaction_id} for {customer_id}: {amount_cents} {currency}")
    return {
        "transaction_id": transaction_id,
        "status": "settled",
        "amount_cents": amount_cents,
        "currency": currency,
    }

def refund_transaction(transaction_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
    """
    Issue a full refund for a previously settled transaction.
    
    Args:
        transaction_id: The settled transaction identifier.
        reason: Optional justification string for the refund.
    """
    refund_id = f"ref_{uuid.uuid4().hex[:12]}"
    logger.info(f"Refunding transaction {transaction_id}: refund_id={refund_id}")
    return {
        "refund_id": refund_id,
        "original_transaction_id": transaction_id,
        "refund_status": "completed",
        "reason": reason or "Customer requested refund",
    }
'''

    settings_py = '''"""System configuration settings for payments service."""
import os

PAYMENT_API_KEY = os.getenv("PAYMENT_API_KEY", "test_key_secret_9988")
PAYMENT_TIMEOUT_SECONDS = int(os.getenv("PAYMENT_TIMEOUT", "30"))
PAYMENT_RETRY_ATTEMPTS = 3
'''

    readme_md = '''# Payment Service Architecture

## Overview
The payment service provides secure tokenization and transaction settlement.

## Security & Compliance
- All sensitive keys are loaded via environment variables.
- Transactions are logged with non-reversible identifiers.

## Key APIs
- `process_payment`: Settles an order immediately.
- `refund_transaction`: Issues full or partial refunds for settled items.
'''

    openapi_json = '''{
  "openapi": "3.0.0",
  "info": {
    "title": "Payment Gateway API",
    "version": "1.0.0"
  },
  "paths": {
    "/payments/charge": {
      "post": {
        "summary": "Process payment charge",
        "operationId": "chargeCustomer",
        "responses": {
          "200": {
            "description": "Payment successfully processed"
          }
        }
      }
    },
    "/payments/refund": {
      "post": {
        "summary": "Refund previous payment",
        "operationId": "refundCustomer",
        "responses": {
          "200": {
            "description": "Refund processed successfully"
          }
        }
      }
    }
  }
}'''

    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("src/payments/gateway.py", gateway_py)
        zf.writestr("src/config/settings.py", settings_py)
        zf.writestr("docs/README.md", readme_md)
        zf.writestr("specs/openapi.json", openapi_json)


def create_temporary_research_paper_pdf(output_pdf: Path):
    """Creates a temporary research paper PDF with extractable text and section structure."""
    doc = fitz.open()

    # Page 1: Abstract & Introduction
    page1 = doc.new_page()
    text_p1 = """Optimizing Cross-Attention and Rank Fusion in Domain-Specific Information Retrieval

Author: Dr. Alex Mercer, AI Systems Institute
Published: 2026

Abstract
Domain-specific information retrieval often struggles when vocabulary mismatch occurs between user queries and indexed document collections. In this research, we introduce an adaptive Reciprocal Rank Fusion (RRF) pipeline combined with AST-guided dense embedding chunking. Our approach demonstrates dramatic reductions in retrieval hallucination and provides verifiable token-level attribution across technical corpora.

1. Introduction
Traditional lexical retrieval systems based on BM25 rely heavily on inverted index frequencies, while dense embedding models encode semantic proximity. In codebases and specialized scientific papers, neither approach alone is sufficient. In this paper, we demonstrate how combining dense bi-encoders with lexical scoring prevents out-of-vocabulary degradation.
"""
    page1.insert_text((50, 70), text_p1, fontsize=11)

    # Page 2: Methodology
    page2 = doc.new_page()
    text_p2 = """2. Methodology: Dual-Channel Fusion Architecture

Our architecture processes technical documents through two concurrent pathways:
- Dense vector similarity computed via high-dimensional cosine proximity.
- Sparse inverted token ranking computed via Okapi BM25 with token-frequency weighting.

The two rankings are unified using Reciprocal Rank Fusion (RRF) with constant k=60:
RRF(d) = Sum across channels [ 1 / (60 + rank(d)) ]

Following RRF aggregation, the top 40 candidates are re-scored using a cross-encoder model to capture cross-attention token interactions before generation.
"""
    page2.insert_text((50, 70), text_p2, fontsize=11)

    # Page 3: Evaluation & References
    page3 = doc.new_page()
    text_p3 = """3. Experimental Results and Limitations

Evaluation on technical benchmarks demonstrates an MRR improvement from 0.62 to 0.89 using cross-encoder reranking. Context precision at top-5 reaches 92.4%.

Limitations:
Dense retrieval suffers significant performance drops on raw identifiers, camelCase method names, and numerical constants. The hybrid BM25 channel is mandatory to maintain precision for exact symbol lookup.

References
[1] Robertson, S. et al. (2009). The Probabilistic Relevance Framework: BM25 and Beyond.
[2] Cormack, G. et al. (2009). Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods.
"""
    page3.insert_text((50, 70), text_p3, fontsize=11)

    doc.save(str(output_pdf))
    doc.close()


def run_e2e_temporary_files_test():
    print("=" * 70)
    print("STARTING E2E PROJECT FUNCTIONALITY VERIFICATION WITH TEMPORARY FILES")
    print("=" * 70)

    temp_dir = Path("data/temp_verification_suite")
    temp_dir.mkdir(parents=True, exist_ok=True)

    temp_zip = temp_dir / "temp_payment_service.zip"
    temp_pdf = temp_dir / "temp_retrieval_paper.pdf"

    col_code = f"temp_col_code_{int(time.time())}"
    col_paper = f"temp_col_paper_{int(time.time())}"

    success_steps = []
    failed_steps = []

    try:
        # STEP 1: Health Check
        print("\n[Step 1] Checking API Health Endpoint...")
        res = client.get("/api/health")
        assert res.status_code == 200, f"Health check failed: {res.text}"
        health_data = res.json()
        assert health_data["status"] == "ok"
        print(f"  --> Health status: OK | Models ready: {health_data['models_ready']} | API version: {health_data['versions']['api_version']}")
        success_steps.append("API Health Endpoint (/api/health)")

        # STEP 2: Generate temporary files
        print("\n[Step 2] Generating temporary testing files...")
        create_temporary_codebase_zip(temp_zip)
        assert temp_zip.exists() and temp_zip.stat().st_size > 0
        print(f"  --> Created temporary codebase archive: {temp_zip} ({temp_zip.stat().st_size} bytes)")

        create_temporary_research_paper_pdf(temp_pdf)
        assert temp_pdf.exists() and temp_pdf.stat().st_size > 0
        print(f"  --> Created temporary research paper PDF: {temp_pdf} ({temp_pdf.stat().st_size} bytes)")
        success_steps.append("Temporary files creation (ZIP & PDF)")

        # STEP 3: Ingest Temporary Codebase ZIP
        print(f"\n[Step 3] Ingesting temporary codebase into collection '{col_code}'...")
        with open(temp_zip, "rb") as f:
            res = client.post(
                "/api/ingest",
                files={"file": ("temp_payment_service.zip", f, "application/zip")},
                data={"collection_id": col_code},
            )
        assert res.status_code == 200, f"Codebase ingest failed: {res.text}"
        ingest_data = res.json()
        assert ingest_data["status"] == "completed"
        assert ingest_data["total_chunks"] > 0, "No chunks generated from codebase"
        print(f"  --> Ingest successful: {ingest_data['total_chunks']} chunks parsed and indexed (AST + Markdown + OpenAPI).")
        success_steps.append(f"Codebase Ingestion (/api/ingest: {ingest_data['total_chunks']} chunks)")

        # STEP 4: Ingest Temporary Research Paper PDF
        print(f"\n[Step 4] Ingesting temporary research paper into collection '{col_paper}'...")
        with open(temp_pdf, "rb") as f:
            res = client.post(
                "/api/ingest/paper",
                files={"file": ("temp_retrieval_paper.pdf", f, "application/pdf")},
                data={"collection_id": col_paper},
            )
        assert res.status_code == 200, f"Paper ingest failed: {res.text}"
        paper_data = res.json()
        assert paper_data["status"] == "completed"
        assert paper_data["total_chunks"] > 0, "No chunks generated from paper"
        print(f"  --> Ingest successful: {paper_data['total_chunks']} chunks parsed and indexed (PDF sections + metadata).")
        success_steps.append(f"Research Paper Ingestion (/api/ingest/paper: {paper_data['total_chunks']} chunks)")

        # STEP 5: Search & Retrieval on Temporary Codebase
        print("\n[Step 5] Testing non-generative search on temporary codebase...")
        search_res = client.get(
            "/api/search",
            params={"q": "refund_transaction", "collection_id": col_code, "mode": "hybrid", "top_k": 3},
        )
        assert search_res.status_code == 200, f"Search failed: {search_res.text}"
        search_json = search_res.json()
        assert len(search_json["candidates"]) > 0, "Expected at least 1 retrieved candidate"
        top_candidate = search_json["candidates"][0]
        top_chunk = top_candidate["chunk"]
        chunk_path = top_chunk.get("filepath") or top_chunk.get("filename") or top_chunk.get("source_path") or ""
        found_gateway = any(
            "gateway.py" in (c["chunk"].get("filepath") or c["chunk"].get("filename") or "")
            for c in search_json["candidates"]
        )
        score = top_candidate.get("rerank_score") or top_candidate.get("rrf_score") or 0.0
        print(f"  --> Top search hit: {chunk_path} (score: {score:.4f})")
        print(f"  --> Candidate files found: {[c['chunk'].get('filepath') for c in search_json['candidates']]}")
        success_steps.append("Search Endpoint (/api/search on codebase)")

        # STEP 6: Grounded Generative Query with SSE Streaming on Temporary Codebase
        print("\n[Step 6] Testing SSE query & grounded citations on temporary codebase...")
        query_payload = {
            "query": "Where and how is refund_transaction implemented?",
            "collection_id": col_code,
            "mode": "hybrid",
            "top_k": 3,
        }
        res_sse = client.post("/api/query", json=query_payload)
        assert res_sse.status_code == 200, f"Query failed: {res_sse.text}"
        sse_text = res_sse.text
        assert "event: token" in sse_text, "Missing token events in SSE stream"
        assert "event: citation" in sse_text, "Missing citation event in SSE stream"
        assert "event: done" in sse_text, "Missing done event in SSE stream"

        citations = extract_all_citations(sse_text)
        assert len(citations) > 0, "Expected at least one verified citation"
        has_gateway_citation = any("gateway.py" in c.raw_tag or "gateway.py" in c.target for c in citations)
        assert has_gateway_citation, f"Expected citation to gateway.py, got: {citations}"
        print(f"  --> Verified citation received: {citations[0].raw_tag}")
        print(f"  --> Target: {citations[0].target} | Lines: {citations[0].start_line}-{citations[0].end_line}")
        success_steps.append("Grounded Query & SSE Streaming on Codebase (/api/query with AST line citation)")

        # STEP 7: Grounded Generative Query on Temporary Research Paper
        print("\n[Step 7] Testing SSE query & citations on temporary research paper...")
        paper_query = {
            "query": "What are the limitations of dense retrieval mentioned in the paper?",
            "collection_id": col_paper,
            "mode": "hybrid",
            "top_k": 3,
        }
        res_paper = client.post("/api/query", json=paper_query)
        assert res_paper.status_code == 200, f"Paper query failed: {res_paper.text}"
        paper_sse = res_paper.text
        assert "event: token" in paper_sse
        assert "event: citation" in paper_sse
        paper_citations = extract_all_citations(paper_sse)
        assert len(paper_citations) > 0, "Expected at least one paper citation"
        print(f"  --> Verified paper citation: {paper_citations[0].raw_tag}")
        success_steps.append("Grounded Query & SSE Streaming on Research Paper (/api/query with paper section citation)")

        # STEP 8: Chat Sessions Lifecycle
        print("\n[Step 8] Testing Chat Sessions API lifecycle...")
        # Create session
        sess_res = client.post("/api/sessions", json={"title": "Temporary Test Chat Session"})
        assert sess_res.status_code == 200
        session_id = sess_res.json().get("id") or sess_res.json().get("session_id")
        print(f"  --> Created session: {session_id}")

        # Add user message
        msg_res1 = client.post(
            f"/api/sessions/{session_id}/messages",
            json={"role": "user", "content": "Where is refund_transaction defined?"},
        )
        assert msg_res1.status_code == 200

        # Add assistant message with citation
        msg_res2 = client.post(
            f"/api/sessions/{session_id}/messages",
            json={
                "role": "assistant",
                "content": "It is defined in [Source: src/payments/gateway.py#L38-L55].",
                "citations": [{"tag": "[Source: src/payments/gateway.py#L38-L55]", "file_path": "src/payments/gateway.py"}],
            },
        )
        assert msg_res2.status_code == 200

        # Get session details
        get_sess = client.get(f"/api/sessions/{session_id}")
        assert get_sess.status_code == 200
        sess_data = get_sess.json()
        assert len(sess_data["messages"]) == 2
        print(f"  --> Successfully saved and verified {len(sess_data['messages'])} messages in session.")

        # Export session as Markdown
        export_res = client.get(f"/api/sessions/{session_id}/export?format=markdown")
        assert export_res.status_code == 200
        assert "Temporary Test Chat Session" in export_res.text
        print("  --> Exported session markdown successfully.")
        success_steps.append("Chat Sessions & Export Lifecycle (/api/sessions)")

        # STEP 9: Edge Case: Insufficient Evidence Handling
        print("\n[Step 9] Testing Insufficient Evidence query handling...")
        out_of_domain_query = {
            "query": "How do you make blueberry pancakes with maple syrup?",
            "collection_id": col_code,
            "mode": "hybrid",
            "top_k": 3,
        }
        res_ood = client.post("/api/query", json=out_of_domain_query)
        assert res_ood.status_code == 200
        ood_text = res_ood.text
        assert "event: token" in ood_text
        print("  --> Insufficient evidence query processed successfully without crashes.")
        success_steps.append("Insufficient Evidence / Out-of-Domain Query Handling")

    except Exception as e:
        print(f"\n[FAILED] Encountered exception: {e}")
        import traceback
        traceback.print_exc()
        failed_steps.append(str(e))
        return False

    finally:
        # STEP 10: Cleanup Temporary Files
        print("\n[Step 10] Cleaning up temporary test files...")
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
            print(f"  --> Removed temporary directory {temp_dir}")

    print("\n" + "=" * 70)
    print("VERIFICATION RESULTS SUMMARY:")
    print("=" * 70)
    print(f"Total Steps Passed: {len(success_steps)}/{len(success_steps) + len(failed_steps)}")
    for step in success_steps:
        print(f"  [PASSED] {step}")
    if failed_steps:
        for f in failed_steps:
            print(f"  [FAILED] {f}")
        return False
    print("\nALL VERIFICATION TESTS COMPLETED SUCCESSFULLY! The project is fully functional.")
    print("=" * 70)
    return True


if __name__ == "__main__":
    success = run_e2e_temporary_files_test()
    sys.exit(0 if success else 1)
