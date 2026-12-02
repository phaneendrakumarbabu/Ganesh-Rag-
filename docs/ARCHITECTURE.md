# Architecture Specification: RAG Technical Documentation & Research Assistant

## 1. High-Level System Architecture

The platform implements an end-to-end, AST-aware, grounded retrieval-augmented generation engine purpose-built for polyglot software repositories and academic research literature.

```mermaid
flowchart TD
    subgraph Phase2["Phase 2: Ingestion & AST Dependency Graph"]
        RawCode["Source Code (Go, Rust, Java, C++, Py, TS)"] --> AST["Pluggable LanguageParser (Tree-Sitter)"]
        RawDocs["PDF Papers & Tech Specs"] --> PDF["PDF Parser (pdfplumber + LaTeX Tables/Eqs)"]
        Incremental["Incremental Watcher / Git Diff"] --> Hasher["SHA-256 Hashing Engine"]
        Hasher --> AST
        Hasher --> PDF
        AST --> DepGraph["SQLite + NetworkX Dependency Graph (Imports, Calls, Types)"]
        AST --> ChunkStore[("Chunk Store")]
        PDF --> ChunkStore
    end

    subgraph Phase3["Phase 3: Hybrid Retrieval & Context Compression"]
        UserQuery["User Query"] --> IntentClass["Intent Classifier (Lexical vs Dense Weights)"]
        UserQuery --> HyDE["HyDE / Query Expansion (LRU Cached)"]
        HyDE --> Dense["Qdrant Vector Search (HNSW Cosine)"]
        HyDE --> BM25["BM25s Lexical Index"]
        Dense & BM25 --> WeightedRRF["Intent-Weighted RRF (k=60)"]
        WeightedRRF --> DepExpand["1-Hop Dependency Expansion (AST Nodes/Edges)"]
        DepExpand --> Reranker["Cross-Encoder Reranker (bge-reranker-large)"]
        Reranker --> Compressor["Context Compression (Header Stripping + Token Budget)"]
    end

    subgraph Phase1["Phase 1: Local LLM Coordination & Arena"]
        Compressor --> ContextAssembler["Context Assembler + num_ctx Budget Enforcer"]
        ContextAssembler --> OllamaPull["Ollama Model Orchestrator (In-App Pull SSE)"]
        OllamaPull --> LLMStream["Streaming Generator (llama3.2, qwen2.5, deepseek)"]
        LLMStream --> ArenaEngine["LLM Arena (Concurrent Dual Generation)"]
        LLMStream --> Templates["Prompt Templates (Reasoning <think> Drawer)"]
    end

    subgraph Phase4["Phase 4: UX, Sessions & Visual Grounding"]
        LLMStream --> StreamSSE["SSE Token & Citation Pipeline"]
        StreamSSE --> SessionDB[("SQLite Session Store (WAL Mode)")]
        StreamSSE --> CitationInspector["Split-Pane Inspector (Code Gutter / PDF Bounding Box)"]
        CitationInspector --> WhyPopover["'Why this chunk?' Provenance Popover"]
        SessionDB --> Exporter["Export Engine (Markdown, LaTeX Footnotes, JSON)"]
    end

    subgraph Phase5["Phase 5: Evaluation, NLI Grounding & Metrics"]
        StreamSSE --> FaithfulnessNLI["Claim-Level NLI Entailment Checker"]
        FaithfulnessNLI --> MetricsPill["Metrics Pill (TTFT, tok/s, Latency, Grounded %)"]
        ChunkStore --> SyntheticQA["Synthetic QA Generator (Ollama + Validation Filter)"]
        SyntheticQA --> RagasMetrics["Ragas Benchmark Suite (MRR, Context Precision, Faithfulness)"]
    end
```

---

## 2. Phase-by-Phase Component Architecture

### Phase 1: Local LLM Orchestration & Arena Mode
1. **In-App Model Pull**:
   - Endpoint: `POST /api/models/pull`
   - Streams Ollama NDJSON progress packets as Server-Sent Events (`status, digest, completed, total, speed_mbps, eta_seconds`).
   - Validates tag format strictly (`^[a-zA-Z0-9_.-]+(:[a-zA-Z0-9_.-]+)?$`).
   - Supports graceful offline detection and asynchronous abort signals.
2. **Context Window Control**:
   - Controls `num_ctx` between 2048 and 32768 tokens, persisted per model in `data/model_configs.json`.
   - Real-time token budget consumption tracking prevents context truncation.
3. **Arena Mode**:
   - Single retrieval phase feeds two models concurrently via `asyncio.gather`.
   - Captures independent Time to First Token (TTFT), tokens/second throughput, total latency, and citation counts.
   - User preference voting persisted in SQLite with win/loss/tie leaderboard tracking.
4. **Prompt Templates & Reasoning Drawer**:
   - Versioned prompt presets: *Strict Code Architect*, *Academic Paper Reviewer*, *Concise QA*.
   - Dynamic regex extraction parses `<think>...</think>` tags emitted by reasoning models (DeepSeek-R1, Qwen-2.5) into a collapsible UI drawer.

### Phase 2: Ingestion & AST Dependency Graph
1. **Tree-Sitter Multi-Language Parser**:
   - Implements `LanguageParser` interface for Python, TypeScript/JavaScript, Go, Rust, Java, and C/C++.
   - Chunks on semantic function, method, class, and interface boundaries with enclosing docstrings and line-exact numbers.
2. **Code Dependency Graph**:
   - Ingests AST nodes and extracted edges (`imports`, `function_calls`, `type_references`) into an embedded SQLite store backed by NetworkX.
   - At query time, top-ranked hits expand by 1-hop across caller/callee/type relations within a strict token budget, labeled as `"via dependency"`.
3. **Research Paper Ingestion**:
   - PDF geometric two-column layout analysis using `pdfplumber`.
   - Extracts structured tables into clean GitHub-flavored Markdown.
   - Extracts mathematical formulas into inline/block `$...$` and `$$...$$` KaTeX expressions.
4. **Incremental Sync Engine**:
   - File-level SHA-256 fingerprinting index in `data/incremental_sync.db`.
   - Detects added, modified, and removed files using disk walking or `git diff <sha>..HEAD`.
   - Idempotently updates Qdrant vector points and BM25 postings while emitting real-time progress via SSE.

### Phase 3: Advanced Hybrid Retrieval & Compression
1. **Query Expansion & HyDE**:
   - Optional local generation of 1–2 technical query rewrites or hypothetical code snippets.
   - Dual retrieval over original and rewritten queries, combined using reciprocal rank fusion.
   - In-memory LRU cache (`@lru_cache(maxsize=256)`) prevents redundant embedding generation.
2. **Intent-Aware RRF Weighting**:
   - Heuristic classifier analyzes code symbols (backticks, snake_case, camelCase, file extensions, error codes).
   - Dynamically shifts RRF weights: lexical-heavy (BM25: 0.7, Dense: 0.3) for identifier queries; dense-heavy (Dense: 0.7, BM25: 0.3) for conceptual queries.
3. **Context Compression**:
   - Strips boilerplate license headers, extraneous import blocks, and repeated signatures.
   - Deduplicates overlapping chunks across sliding windows and enforces token budgeting derived from active `num_ctx`.

### Phase 4: UX, Split-Pane Grounding & Sessions
1. **Chat Session Management**:
   - SQLite backend store (`data/chat_sessions.db`) operating in WAL mode.
   - CRUD API for sessions: creation, retrieval, renaming, pinning, and deletion.
   - Full export to Markdown, LaTeX (with citations converted to footnotes), and JSON.
2. **Split-Pane Evidence Inspector**:
   - Clicking a citation chip (`[Source: src/auth/service.py#L20-L50]`) activates a resizable pane displaying syntax-highlighted code with gutter line highlight and auto-scroll.
   - Academic papers display geometric bounding highlights.
3. **"Why this chunk?" Provenance Popover**:
   - Discloses exact ranking metrics: Dense Cosine Rank & Score, BM25 Okapi Rank & Score, RRF Position, Cross-Encoder Score, Intent Weights, and AST Dependency tag.

### Phase 5: Grounding Verification & Evaluation
1. **Claim-Level NLI Faithfulness**:
   - Sentences in model outputs are checked against cited chunks using a token-level entailment classifier.
   - Categorizes outputs: `Grounded (>=85%)`, `Partly grounded (50-84%)`, or `Potential speculation (<50%)`.
   - Highlights ungrounded claims in the UI with interactive review.
2. **Synthetic QA Generation & Ragas Benchmarks**:
   - Synthesizes 20 validated question-context-answer triples per corpus using local Ollama.
   - Validates triples for lexical grounding and question well-formedness.
   - Computes empirical Ragas metrics: MRR, Context Precision@K, Faithfulness, and Answer Relevancy.
3. **Live Metrics Pill**:
   - Displays real-time TTFT, generation speed (tokens/sec), retrieval latency, reranker latency, total response time, and context token footprint.
