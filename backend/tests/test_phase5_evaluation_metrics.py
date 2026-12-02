import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.generation.faithfulness import verify_faithfulness
from app.evaluation.synthetic_qa import synthetic_qa_generator

client = TestClient(app)


def test_faithfulness_nli_verification():
    # 1. Fully grounded answer
    cited_chunks = [
        {
            "content": "The verify_jwt function decodes JSON Web Tokens and validates signature using RS256 algorithm with public key."
        },
        {
            "content": "Sessions are stored in an encrypted SQLite database with WAL mode enabled."
        },
    ]

    grounded_answer = "The verify_jwt function decodes JSON Web Tokens and validates the RS256 signature using a public key. Sessions are stored in SQLite with WAL mode."
    res_grounded = verify_faithfulness(grounded_answer, cited_chunks)

    assert res_grounded.score >= 0.80
    assert res_grounded.label in ["Grounded", "Partly grounded"]
    assert res_grounded.total_claims >= 1
    assert len(res_grounded.unsupported_sentences) == 0

    # 2. Speculative answer with fabricated claims
    speculative_answer = "The system flies spaceships to Mars at hyperdrive velocity using antimatter reactors."
    res_speculative = verify_faithfulness(speculative_answer, cited_chunks)

    assert res_speculative.score < 0.50
    assert res_speculative.label == "Potential speculation"
    assert len(res_speculative.unsupported_sentences) > 0


@pytest.mark.asyncio
async def test_synthetic_qa_generator_direct():
    from app.models.chunk import Chunk
    from app.generation.llm import FakeLLM

    chunk = Chunk.create(
        collection_id="test_corpus",
        content="FastAPI provides high-performance asynchronous REST APIs in Python. It supports OpenAPI documentation out of the box with Pydantic v2 schemas.",
        source_type="code",
        filepath="backend/app/main.py",
        start_line=1,
        end_line=20,
    )

    llm = FakeLLM(scripted_responses=[
        '{"question": "What schema library does FastAPI use?", "answer": "FastAPI uses Pydantic v2 schemas."}'
    ])

    triples = await synthetic_qa_generator.generate_dataset(
        chunks=[chunk],
        corpus_id="test_corpus",
        llm=llm,
        n_samples=1,
    )
    assert len(triples) == 1
    t = triples[0]
    assert t.question == "What schema library does FastAPI use?"
    assert "Pydantic v2" in t.ground_truth
    assert t.is_valid is True

    # Test full evaluation report run
    llm2 = FakeLLM(scripted_responses=[
        '{"question": "What schema library does FastAPI use?", "answer": "FastAPI uses Pydantic v2 schemas."}'
    ])
    report = await synthetic_qa_generator.run_evaluation(
        corpus_id="test_corpus",
        chunks=[chunk],
        llm=llm2,
        model_name="fake-llm",
        n_samples=1,
    )
    assert report.run_id.startswith("eval_")
    assert report.mrr > 0
    assert report.faithfulness > 0
    assert report.valid_triples_count == 1


def test_synthetic_qa_api_endpoints():
    from app.models.chunk import Chunk
    from app.api.ingest import _chunk_store

    test_chunk = Chunk.create(
        collection_id="eval_coll",
        content="The AST parser uses Tree-sitter for Go, Rust, Java, and C++ to extract function signatures and docstrings.",
        source_type="code",
        filepath="backend/app/ingestion/language_parser.py",
        start_line=1,
        end_line=30,
    )
    _chunk_store[test_chunk.chunk_id] = test_chunk

    payload = {
        "collection_id": "eval_coll",
        "n_samples": 2,
        "model_name": "test-eval-model",
    }

    res = client.post("/api/evaluation/synthetic", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert "run_id" in data
    assert data["corpus_id"] == "eval_coll"
    assert data["mrr"] > 0
    assert data["faithfulness"] > 0
    assert "triples" in data

    # Check history
    runs_res = client.get("/api/evaluation/synthetic/runs")
    assert runs_res.status_code == 200
    runs_data = runs_res.json()
    assert len(runs_data["runs"]) > 0
    assert any(r["run_id"] == data["run_id"] for r in runs_data["runs"])
