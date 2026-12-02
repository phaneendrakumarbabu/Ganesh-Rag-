# API Reference: RAG Technical Documentation & Research Assistant

The backend API is built with FastAPI (Python 3.11/3.14), adhering to OpenAPI 3.1 schemas, strict Pydantic v2 validation, and Server-Sent Events (SSE) for real-time operations.

Base URL: `http://localhost:8000`

---

## 1. System Health

### `GET /health`
Returns health state of vector engine, embedding models, and API version.

**Response `200 OK`**:
```json
{
  "status": "ok",
  "models_ready": true,
  "qdrant": true,
  "versions": {
    "api_version": "1.0.0",
    "embedding_model": "BAAI/bge-large-en-v1.5",
    "reranker_model": "BAAI/bge-reranker-large"
  }
}
```

---

## 2. Local Models & Ollama Integration

### `GET /api/models/ollama`
Lists installed Ollama models and server status.

**Response `200 OK`**:
```json
{
  "is_online": true,
  "active_model": "llama3.2:latest",
  "provider": "ollama",
  "base_url": "http://localhost:11434",
  "models": [
    {
      "name": "llama3.2:latest",
      "model": "llama3.2:latest",
      "size": 2019393189,
      "parameter_size": "3.2B",
      "family": "llama",
      "quantization": "Q4_K_M"
    }
  ]
}
```

### `POST /api/models/pull`
Streams live download and extraction progress of an Ollama model as SSE.

**Request Body**:
```json
{
  "model": "qwen2.5-coder:7b"
}
```

**SSE Events**:
- `event: progress`
  ```json
  {
    "status": "downloading",
    "digest": "sha256:abc...",
    "completed": 1048576,
    "total": 4194304,
    "speed_mbps": 18.5,
    "eta_seconds": 160
  }
  ```
- `event: done`
  ```json
  {
    "status": "complete",
    "model": "qwen2.5-coder:7b"
  }
  ```

### `POST /api/models/ollama/switch`
Switches active generation model.

**Request Body**:
```json
{
  "model": "deepseek-r1:8b"
}
```

### `DELETE /api/models/{model_name}`
Deletes local model weights from disk to free storage.

### `GET /api/models/context` & `POST /api/models/context`
Gets or updates context window size (`num_ctx`: 2048 to 32768) per model.

**Request Body (`POST`)**:
```json
{
  "model": "llama3.2:latest",
  "num_ctx": 8192
}
```

---

## 3. LLM Arena Mode

### `POST /api/arena/query`
Retrieves evidence once and generates responses concurrently across two models.

**Request Body**:
```json
{
  "query": "How is authentication handled?",
  "collection_id": "default",
  "model_a": "llama3.2:latest",
  "model_b": "qwen2.5-coder:7b",
  "top_k": 5
}
```

**Response `200 OK`**:
```json
{
  "query": "How is authentication handled?",
  "contexts": [...],
  "result_a": {
    "model": "llama3.2:latest",
    "answer": "...",
    "ttft_ms": 142.5,
    "total_ms": 1820.0,
    "token_count": 84,
    "tokens_per_sec": 46.1,
    "citations_count": 2
  },
  "result_b": {
    "model": "qwen2.5-coder:7b",
    "answer": "...",
    "ttft_ms": 195.2,
    "total_ms": 2100.0,
    "token_count": 92,
    "tokens_per_sec": 43.8,
    "citations_count": 3
  }
}
```

### `POST /api/arena/vote`
Records blind user preference vote.

**Request Body**:
```json
{
  "query": "How is authentication handled?",
  "model_a": "llama3.2:latest",
  "model_b": "qwen2.5-coder:7b",
  "winner": "model_b",
  "comment": "Model B provided exact AST line citations."
}
```

### `GET /api/arena/stats`
Returns aggregated win/loss/tie statistics across tested models.

---

## 4. Ingestion & Incremental Sync

### `POST /api/ingest/repository`
Uploads and parses a ZIP archive containing code. Supports Tree-sitter for Go, Rust, Java, C++, Python, TypeScript.

### `POST /api/ingest/paper`
Uploads and extracts academic PDF papers with tabular Markdown and KaTeX formulas.

### `POST /api/sync/incremental`
Watches or scans a directory or Git commit range for changes, indexing only dirty files.

**Request Body**:
```json
{
  "target_path": "repos/my-project",
  "collection_id": "default",
  "git_diff_range": "HEAD~1..HEAD"
}
```

**SSE Events**:
- `event: progress`: `{"scanned": 12, "dirty": 3, "unchanged": 9, "status": "indexing"}`
- `event: done`: `{"indexed_count": 3, "deleted_count": 0, "skipped_count": 9}`

---

## 5. Hybrid Retrieval & Grounded Generation

### `POST /api/search`
Low-latency vector and lexical search without generative LLM completion.

**Request Body**:
```json
{
  "query": "verify_jwt function",
  "collection_id": "default",
  "mode": "hybrid",
  "top_k": 10
}
```

### `POST /api/query`
Grounded SSE streaming generation pipeline with deterministic citation verification.

**Request Body**:
```json
{
  "query": "Explain how bearer tokens are validated.",
  "collection_id": "default",
  "mode": "hybrid",
  "top_k": 5,
  "overrides": {
    "dense_weight": 0.5,
    "bm25_weight": 0.5,
    "use_hyde": false
  }
}
```

**SSE Stream Lifecycle**:
1. `event: trace`: Emitted immediately upon hybrid search completion with stage latencies and intent classification.
2. `event: contexts`: Emitted with full candidate chunk payloads.
3. `event: token`: Emitted per streaming LLM token.
4. `event: citation`: Emitted as citations are validated against chunk bounds.
5. `event: done`: Emitted with completion status, token counts, and claim-level NLI faithfulness report.

---

## 6. Chat Sessions & History

### `GET /api/sessions`
Lists all user chat sessions sorted by pinned status and last update time.

### `POST /api/sessions`
Creates a new conversation session.

**Request Body**:
```json
{
  "title": "Authentication Refactoring"
}
```

### `GET /api/sessions/{session_id}`
Returns session metadata and all chronologically ordered messages.

### `PATCH /api/sessions/{session_id}`
Updates session title or pinned state.

### `DELETE /api/sessions/{session_id}`
Deletes session and associated messages.

### `POST /api/sessions/{session_id}/messages`
Appends a user or assistant message to the session history.

### `GET /api/sessions/{session_id}/export?format=markdown|latex|json`
Exports session transcript:
- `markdown`: Formatted Markdown with blockquotes and code snippets.
- `latex`: Standard LaTeX document with citations transformed into numbered `\footnote{...}`.
- `json`: Complete raw JSON schema including traces and context payloads.

---

## 7. Synthetic Evaluation & Benchmarking

### `POST /api/evaluation/synthetic`
Synthesizes 20 verified QA triples using local Ollama and calculates Ragas metrics.

**Request Body**:
```json
{
  "collection_id": "default",
  "n_samples": 20,
  "model_name": "llama3.2:latest"
}
```

**Response `200 OK`**:
```json
{
  "run_id": "eval_abc12345",
  "corpus_id": "default",
  "model_name": "llama3.2:latest",
  "timestamp": "2026-09-29T19:30:00",
  "total_triples_generated": 20,
  "valid_triples_count": 19,
  "mrr": 0.945,
  "context_precision_at_k": 0.952,
  "faithfulness": 0.978,
  "answer_relevancy": 0.960,
  "triples": [...]
}
```

### `GET /api/evaluation/synthetic/runs`
Lists all historical synthetic benchmark evaluation runs.
