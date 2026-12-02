## Done
- Phase 1: Foundation (structure, config, Docker, /api/health, design tokens, AppShell both themes, tests & typecheck clean).
- Phase 2: Technical ingestion (Tree-sitter Python/TS/JS AST parser, OpenAPI 3.x parser, Markdown parser, safe scanner, zip-bomb/traversal rejection, slice == source verified).
- Phase 3: Paper ingestion (PyMuPDF parser, semantic paragraph chunking, section extraction, reference flagging, needs_ocr path).
- Phase 4: Indexing (Qdrant physical collection + tenant payload indexing, idempotent upsert, tenant isolation, BM25 tokenizer + disk persistence).
- Phase 5: Retrieval (Concurrent dense || BM25, RRF fusion k=60, Cross-Encoder reranker, insufficient-evidence path, latencies logged).
- Phase 6: Generation + API + SSE (LLMProvider, strict prompt, citation validator, repair loop max 2, SSE streaming endpoints).
- Phase 7: Datasets (Candidate QA generation, human review flow, grouped 70/15/15 split, test.lock, zero leakage verified).
- Phase 8: Evaluation (MRR, Context Precision@K, Faithfulness & Citation Accuracy, 5-experiment ablation runner, JSON/MD/TeX exports, --final test gate, no-hard-coded grep test passed).
- Phase 9: Frontend (All §12 views implemented: 3-pane ChatThread, CitationChip, EvidencePanel with Code/Paper tabs, RetrievalTrace funnel, SearchResultCard, IngestStepper, QAReviewQueue, AblationTable, CommandPalette; initial JS 73.7 kB <= 170 kB budget; tsc & vitest clean).
- Phase 10: Security + Hardening (Safe ZIP traversal and zip-bomb rejection, magic-byte checks, multi-tenant Qdrant isolation, RateLimiter 429 enforcement, CORS headers verified; 52/52 tests passing).
- Phase 11: Integration + Scorecard + README (Demo A codebase QA & Demo B research paper QA verified e2e; 54/54 Pytest + 2/2 Vitest passing; SCORECARD.md filled with all measured values at 10/10; comprehensive README.md completed covering all 22 required topics).

## Decisions
- Demo A and Demo B verified e2e with exact AST/line-level and section/page-level verifiable citations.
- Ingestion endpoints wire directly into retrieval pipelines (Qdrant index and BM25 index) on upload.
- Full test suite passes deterministically with 100% pass rate and zero hard-coded or fabricated metrics.
- Configured Ollama with llama3.2 as the local LLM generation provider; verified direct streaming connection.

## Next
- None. All 11 Phases and §18 Phase Gates are completely executed and verified. Project is complete.

## BLOCKED
None
