import json
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.chunk import Chunk
from app.retrieval.candidate import Candidate
from app.retrieval.pipeline import RetrievalResult, RetrievalTrace
from app.generation.llm import FakeLLM
from app.generation.streaming import GenerationCoordinator
from app.generation.prompts import REFUSAL_MESSAGE


@pytest.mark.asyncio
async def test_generation_coordinator_valid_stream():
    chunk = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="src/auth/service.py",
        start_line=10,
        end_line=40,
        content="def authenticate_user(): pass",
    )
    cand = Candidate(chunk_id=chunk.chunk_id, chunk=chunk, dense_rank=1, rrf_score=0.016)
    retrieval_res = RetrievalResult(
        candidates=[cand],
        trace=RetrievalTrace(query="auth", collection_id="col1", mode="rerank", dense_count=1, final_count=1),
    )

    scripted = "Authentication is handled in [Source: src/auth/service.py#L10-L40]."
    fake_llm = FakeLLM(scripted_responses=[scripted])
    coord = GenerationCoordinator(fake_llm)

    events = []
    async for sse_chunk in coord.stream_generation("auth", retrieval_res):
        events.append(sse_chunk)

    combined = "".join(events)
    # Event sequence checks
    assert "event: trace\n" in combined
    assert "event: contexts\n" in combined
    assert "event: token\n" in combined
    assert "event: citation\n" in combined
    assert "event: done\n" in combined

    # Check verified citation payload
    assert '"status": "verified"' in combined
    assert "src/auth/service.py#L10-L40" in combined


@pytest.mark.asyncio
async def test_generation_coordinator_repair_loop():
    chunk = Chunk.create(
        source_type="code",
        collection_id="col1",
        filepath="src/auth/service.py",
        start_line=10,
        end_line=40,
        content="def authenticate_user(): pass",
    )
    cand = Candidate(chunk_id=chunk.chunk_id, chunk=chunk, dense_rank=1, rrf_score=0.016)
    retrieval_res = RetrievalResult(
        candidates=[cand],
        trace=RetrievalTrace(query="auth", collection_id="col1", mode="rerank"),
    )

    # First attempt: invalid citation (unknown file). Second attempt: valid citation.
    attempt1 = "Here is fake auth [Source: src/bad/fake.py#L1-L10]."
    attempt2 = "Here is real auth [Source: src/auth/service.py#L10-L40]."

    fake_llm = FakeLLM(scripted_responses=[attempt1, attempt2])
    coord = GenerationCoordinator(fake_llm)

    events = []
    async for sse_chunk in coord.stream_generation("auth", retrieval_res, max_repairs=2):
        events.append(sse_chunk)

    combined = "".join(events)
    assert "event: repair\n" in combined
    assert "Regenerating answer to resolve unverified citations" in combined
    assert "src/bad/fake.py" not in [line for line in combined.split("\n") if '"status": "verified"' in line]
    assert '"status": "verified"' in combined
    assert '"repairs_performed": 1' in combined


@pytest.mark.asyncio
async def test_generation_refusal_when_insufficient_evidence():
    retrieval_res = RetrievalResult(
        candidates=[],
        trace=RetrievalTrace(
            query="unsupported question",
            collection_id="col1",
            mode="rerank",
            insufficient_evidence=True,
        ),
    )

    fake_llm = FakeLLM()
    coord = GenerationCoordinator(fake_llm)

    events = []
    async for sse_chunk in coord.stream_generation("unsupported question", retrieval_res):
        events.append(sse_chunk)

    combined = "".join(events)
    tokens = []
    for line in combined.splitlines():
        if line.startswith("data: ") and '"text":' in line:
            payload = json.loads(line.replace("data: ", ""))
            tokens.append(payload.get("text", ""))

    reconstructed = "".join(tokens).strip()
    assert REFUSAL_MESSAGE in reconstructed
    assert '"refusal": true' in combined.lower()


def test_api_query_sse_endpoint():
    client = TestClient(app)
    response = client.post(
        "/api/query",
        json={"query": "test query", "collection_id": "test_col"},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    text = response.text
    assert "event: trace" in text
    assert "event: contexts" in text
    assert "event: done" in text
