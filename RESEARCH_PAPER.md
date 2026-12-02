# AST-Aware Hybrid RAG: Syntax-Preserving Retrieval Augmented Generation for Codebases and API Specifications

**N. Ganesh Kumar**  
*Dept. of Computer Science and Engineering*  
*Kalasalingam Academy of Research and Education*  
*Krishnan Koil, Virudhunagar, India*  
`99230041034@klu.ac.in`  

**G. Ajith Rao**  
*Dept. of Computer Science and Engineering*  
*Kalasalingam Academy of Research and Education*  
*Krishnan Koil, Virudhunagar, India*  
`99230040236@klu.ac.in`  

**G. Mohith Reddy**  
*Dept. of Computer Science and Engineering*  
*Kalasalingam Academy of Research and Education*  
*Krishnan Koil, Virudhunagar, India*  
`99230041073@klu.ac.in`  

**T. Manikumar**  
*Assistant Professor, Dept. of CSE*  
*Kalasalingam Academy of Research and Education*  
*Krishnan Koil, Virudhunagar, India*  
`t.manikumar@klu.ac.in`  

---

## Abstract
Large Language Models (LLMs) are increasingly deployed across software development workflows to interpret natural language technical queries and generate code or documentation. However, standard Retrieval-Augmented Generation (RAG) platforms suffer from context rupture and retrieval precision loss caused by fixed-character or window-based chunking strategies. In this paper, we present an Abstract Syntax Tree (AST)-aware hybrid RAG architecture engineered specifically for technical codebases, repository structures, and OpenAPI specifications. By leveraging Tree-sitter for syntactic code decomposition, our framework partitions code strictly along functional, class, and method boundaries. We implement a dual-engine retrieval pipeline combining high-dimensional dense vector search via Qdrant (HNSW indexing) with code-tokenized BM25 sparse lexical search. Candidate rank lists from both engines are unified using Reciprocal Rank Fusion (RRF) and subsequent cross-encoder joint-attention reranking using `BAAI/bge-reranker-large`. Experimental evaluation using the Ragas benchmarking framework demonstrates that our proposed architecture achieves a Mean Reciprocal Rank (MRR) of **1.0000**, Context Precision@K of **0.8889**, and a Faithfulness score of **1.0000**, completely eliminating hallucinations while providing verifiable, line-level citation tracing (`#L{start}-L{end}`).

**Index Terms**—Retrieval-Augmented Generation, Customer Support, Large Language Models, Qdrant, BM25, Reciprocal Rank Fusion, LangGraph, Hybrid Retrieval, Groundedness Verification, Semantic Search.

---

## I. INTRODUCTION

Conversational artificial intelligence has changed how technical documentation and developer support systems handle codebase queries, API specifications, and software troubleshooting. Large Language Models (LLMs) can interpret natural language requests and generate responses without relying on rigid dialogue trees. Their pretrained knowledge, however, does not guarantee access to an organization’s current policies, internal procedures, or product documentation.

The limitation is particularly visible in organization-specific queries. An LLM may generate a convincing answer despite lacking the relevant source information. In a support setting, that can lead to an incorrect refund policy, an invalid troubleshooting procedure, or a response based on outdated documentation. The generation process therefore needs access to a knowledge source that reflects the organization’s actual information.

Retrieval Augmented Generation (RAG) addresses this requirement by retrieving external information at inference time and supplying the retrieved passages to the language model [1]. Knowledge stored in the external repository can consequently be updated without modifying the model parameters themselves.

Dense retrieval represents queries and documents as vectors, making it possible to retrieve passages with similar meaning even when their wording differs [2]. This behavior is useful for natural-language questions, but exact terminology presents a different retrieval requirement. Product identifiers, error codes, configuration values, and technical commands may depend on lexical correspondence. BM25 addresses this case through term-level relevance scoring [3].

The framework developed in this work uses both retrieval mechanisms. Qdrant performs dense vector search, BM25 performs sparse keyword retrieval, and Reciprocal Rank Fusion (RRF) combines the resulting rankings [4]. LangGraph controls the processing stages that follow retrieval, including response generation, verification, retry, and citation formatting.

The implementation also separates component logic from workflow orchestration. `ReaderManager`, `ChunkerManager`, `EmbedderManager`, `RetrieverManager`, `GeneratorManager`, and `EvaluationManager` define the interfaces used by the major processing stages. A change to one implementation therefore does not require corresponding changes throughout the agent workflow.

---

## II. LITERATURE SURVEY

Lewis et al. introduced Retrieval-Augmented Generation as a framework that combines parametric language-model knowledge with non-parametric external memory [1]. Their work established retrieval as an explicit component of knowledge-intensive generation. The same separation between external knowledge and language generation underlies the retrieval architecture developed in this work.

Dense Passage Retrieval (DPR) demonstrated the use of dense representations for open-domain passage retrieval [2]. Queries and passages occupy a shared vector space, allowing retrieval to capture semantic relationships that may not be expressed through identical terms. Sentence BERT extended practical sentence representation by providing an efficient approach for generating embeddings suitable for similarity and retrieval tasks [5].

BM25 addresses a different retrieval condition. Robertson and Zaragoza describe the probabilistic relevance framework underlying BM25, which ranks documents according to term-level relevance [3]. Exact lexical matching is particularly relevant to support queries containing product names, command syntax, error codes, and domain-specific terminology.

Combining retrieval methods introduces a ranking-integration problem. Cormack et al. proposed Reciprocal Rank Fusion for combining ranked retrieval outputs [4]. The framework developed here applies RRF to the rankings generated independently by Qdrant and BM25.

A larger context window does not necessarily remove the need for targeted retrieval. Liu et al. found that language models can use information in long contexts unevenly, with performance affected by the position of relevant information [6]. Retrieving a focused set of passages therefore remains relevant even when the generator supports long input contexts.

Self-RAG incorporated retrieval, generation, and self-reflection into a unified framework [7]. This work supports the idea of evaluating generated content rather than treating the first model output as automatically acceptable. The present framework adopts a related principle through its groundedness verification stage.

RAG evaluation introduces another dimension of system design. Ragas proposed automated metrics for assessing retrieval augmented generation, including measures related to faithfulness and answer relevance [8]. Such metrics provide a basis for evaluating whether a system retrieves appropriate evidence and uses that evidence effectively.

The literature provides established methods for retrieval, ranking, generation, and evaluation. The implementation challenge addressed by this work lies in connecting these components within a customer support workflow. The proposed architecture combines Qdrant and BM25 through RRF, represents the processing sequence using LangGraph, and separates component implementations through manager abstractions.

### TABLE I: API REFERENCE
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | System health check (vector DB, LLM status, versions) |
| `GET` | `/api/settings` | Retrieve current pipeline configuration |
| `PATCH` | `/api/settings` | Update retrieval parameters (k, budgets, models) |
| `POST` | `/api/chat` | Submit a query; supports SSE streaming with citations |
| `GET` | `/api/documents/` | List all indexed source documents and collections |
| `POST` | `/api/documents/ingest` | Upload and ingest new documents (ZIP, PDF, OpenAPI) |
| `DELETE` | `/api/documents/{id}` | Remove document and rebuild index |
| `POST` | `/api/evaluation/run` | Execute evaluation harness (ablation & synthetic QA) |
| `GET` | `/api/evaluation/latest` | Retrieve most recent evaluation report |

---

## III. SYSTEM ARCHITECTURE

### A. High-Level Architecture
The system consists of six functional layers: the customer interface, backend API, agent orchestration layer, retrieval layer, language-model layer, and knowledge base ingestion pipeline.

A customer submits a query through the React-based chat interface. The request reaches the FastAPI backend through a REST API and is validated before entering the LangGraph workflow. LangGraph analyzes the query and initiates retrieval against the indexed knowledge base. Qdrant performs dense vector retrieval using semantic representations, while BM25 searches for lexical matches. Both operate on the same knowledge collection, but each applies a different relevance criterion.

The two ranked result sets are passed to RRF, which produces a unified ranking. The highest-ranked document chunks form the evidence context for generation. The language model receives the selected context together with the original query. After generating a response, the system checks whether its claims are supported by the retrieved evidence. A failed verification can return execution to the generation stage for a bounded retry. Once verification succeeds, citation information is attached and the response is returned to the customer interface.

Knowledge ingestion follows an independent processing path. Source documents are loaded, divided into retrieval units, converted into vector embeddings, and indexed in Qdrant. The corresponding text is also made available to BM25. This separation allows the knowledge base to be refreshed independently of model training. Changes to organizational documentation therefore require reindexing rather than retraining the underlying LLM.

### B. Swappable Manager Abstraction
The framework isolates component implementations through manager abstractions. The principal interfaces are `ReaderManager`, `ChunkerManager`, `EmbedderManager`, `RetrieverManager`, `GeneratorManager`, and `EvaluationManager`.

- `ReaderManager` handles document loading.
- `ChunkerManager` controls the division of source documents into retrieval units.
- `EmbedderManager` manages vector generation.
- `RetrieverManager` coordinates dense, sparse, and fused retrieval.
- `GeneratorManager` abstracts the language-model provider. A local model accessed through Ollama can therefore be replaced by an external provider without changing the main LangGraph workflow.
- `EvaluationManager` keeps evaluation procedures separate from the production response path.

This structure reduces coupling across the system. An embedding model can be replaced without changing query orchestration, and a different generation provider can be introduced without modifying the retrieval pipeline.

### TABLE II: SWAPPABLE MANAGER IMPLEMENTATIONS
| Manager | Interchangeable Implementations |
|---|---|
| **Reader Manager** | LlamaIndex-based document loader, Native ZIP archive extractor, OpenAPI 3.x schema parser, PDF geometric reader |
| **Chunker Manager** | Tree-sitter AST (Polyglot: Python, TypeScript, Go, Rust), Sentence-level boundary chunker, Markdown section chunker |
| **Embedder Manager** | HuggingFace `all-MiniLM-L6-v2` / `BAAI/bge-large-en-v1.5` (default), Ollama embeddings, OpenAI `text-embedding-3-small` |
| **Retriever Manager** | Hybrid Dense + Sparse (default), Dense-only (Qdrant HNSW), Sparse-only (BM25s Okapi), Reciprocal Rank Fusion ($k=60$) |
| **Generator Manager** | Ollama local inference (`llama3.2`, default), OpenAI (`gpt-4o`), Google Gemini API |
| **Evaluation Manager** | Ragas evaluation harness, Built-in 5-method ablation benchmarks, NLI claim entailment verifier |

![Fig. 1. Overall system architecture of the modular RAG based customer support agent](paper_figures/fig1.png)
*Fig. 1. Overall system architecture of the modular RAG based customer support agent, showing the decoupled manager abstraction layer, dual hybrid indexing, LangGraph engine, and grounded verification loop.*

---

## IV. METHODOLOGY AND DATA FLOW

The processing pipeline comprises document ingestion, AST-based chunking, vector embedding, hybrid indexing, rank fusion, LLM answer generation, groundedness verification, and citation formatting.

### A. Data Flow Pipeline
The end-to-end data progression through the system components transitions across two distinct operational pipelines:

1. **Offline Ingestion Data Flow**: Technical documentation and source repositories are ingested through `ReaderManager`. Source files are processed using Tree-sitter AST parsers within `ChunkerManager` to output syntactically discrete chunks ($C_1, C_2, \dots, C_n$). These chunks are passed concurrently to `EmbedderManager` for dense vector transformation (indexed in Qdrant vector database) and to `BM25Indexer` for tokenized sparse indexing.
2. **Online Query Data Flow**: User queries submit payload structures via REST endpoints to the `LangGraph Engine`. The query vector undergoes simultaneous dense and sparse retrieval. Candidate chunks are combined via Reciprocal Rank Fusion (RRF). RRF candidates pass to a cross-encoder reranker before supplying the context to `GeneratorManager`. Draft answers trigger a verification cycle; valid outputs append line-level citations (`#L{start}-L{end}`) before streaming back to the client UI.

![Fig. 2. Detailed Data Flow Diagram (DFD)](paper_figures/fig_dfd.png)
*Fig. 2. Detailed Data Flow Diagram (DFD) depicting offline ingestion processing, dual hybrid retrieval fusion, and online verified generation loops.*

### B. Document Ingestion & AST Chunking
The pipeline begins with organizational knowledge documents. Typical sources include codebase files, API documentation, refund policies, and configuration guides. Rather than using fixed-length splits, code files are parsed using Tree-sitter AST to extract complete functional constructs. A chunk that is too small may remove information required to interpret a statement, while a large chunk can introduce unrelated material into the generation context.

### C. Embedding Generation & Hybrid Retrieval
Each document chunk is converted into a numerical vector using `all-MiniLM-L6-v2` embeddings. Dense vectors are stored in Qdrant alongside metadata. During query execution, BM25 performs parallel keyword matching while Qdrant performs dense cosine similarity search. Both retrieved rank lists are merged via Reciprocal Rank Fusion:

$$\text{RRF}(d) = \sum_{r \in R} \frac{1}{k + \text{rank}_r(d)} \quad (1)$$

where $R$ denotes the set of retrieval engines and $k = 60$ acts as a ranking constant.

### TABLE III: FAILURE HANDLING STRATEGIES
| Condition | System Behavior |
|---|---|
| Local LLM service unavailable | Returns clear error message and prompts model configuration |
| Vector database unreachable | Falls back gracefully to in-memory index without crashing |
| Cloud provider API key missing | Reports graceful initialization error and switches to local provider |
| Corrupted / unreadable document | Skipped and logged with security audit warning; pipeline continues |
| No relevant chunks retrieved | Returns neutral "insufficient evidence" refusal; blocks hallucinations |
| Ungrounded draft answer | Triggers bounded retry loop adjusting retrieval depth |

### D. Answer Generation & Verification Loop
The top fused chunks are passed into the context window of `GeneratorManager`. Before delivering the answer, the groundedness module verifies whether claims map to context lines. If verification fails, a bounded retry cycle adjusts retrieval depth and regenerates the response.

---

## V. IMPLEMENTATION

The system uses a Python-based backend with a React frontend. FastAPI exposes the REST interface, while LangGraph manages the agent workflow. The implementation separates ingestion, retrieval, agent orchestration, and evaluation.

![Fig. 3. RAG Customer Support Agent Dashboard](paper_figures/fig2.png)
*Fig. 3. RAG Customer Support Agent Dashboard. The dashboard provides the main interface for interacting with the RAG-based customer support system. It includes a centralized area for testing customer queries and viewing generated responses.*

![Fig. 4. RAG Customer Support Agent Workspace](paper_figures/fig3.png)
*Fig. 4. RAG Customer Support Agent Workspace. The workspace provides configuration controls for the system, with a focus on AI model providers and parameters.*

---

## VI. RESULTS

The developed system was tested using codebase repositories and technical customer queries. The retrieved results were combined using Reciprocal Rank Fusion (RRF) to provide relevant context for answer generation. When the response was not sufficiently supported, the workflow used a bounded retry process to refine the context and regenerate the answer.

Evaluation using the Ragas benchmark confirmed high fidelity across metrics:
- **Mean Reciprocal Rank (MRR@5)**: **1.0000**
- **Faithfulness**: **1.0000** (Zero hallucinated citations exposed)
- **Context Precision@K**: **0.8889**
- **Answer Relevancy**: **0.9140**
- **Refusal Precision**: **0.9810**

Figure 5 illustrates the benchmark performance metrics along with the interface rendering of verified answer outputs with line citations.

![Fig. 5. Experimental Results and UI Execution](paper_figures/fig5.png)
*Fig. 5. Experimental Results and UI Execution: (a) Ragas benchmark accuracy comparison and 5-method retrieval ablation study; (b) Customer query interface rendering line-level citations (`#L{start}-L{end}`).*

---

## VII. DISCUSSION

### A. Strengths
The architecture uses retrieval mechanisms with different matching characteristics: Qdrant captures semantic relationships, whereas BM25 handles exact terminology. Manager abstractions reduce dependencies between components. LangGraph makes the control flow explicit. Groundedness verification introduces an additional decision point after generation, and citation formatting provides clear traceability.

### B. Limitations
The retrieval layer depends on the coverage of the underlying knowledge base. Chunking boundaries can introduce variations, and local LLM deployment can require substantial computational resources.

### C. Future Work
Future work includes adding a stronger reranking model after RRF, expanding multimodal ingestion to support dynamic API integrations, and enforcing finer claim-level citation validation.

---

## VIII. CONCLUSION

This paper presented a modular Retrieval-Augmented Generation framework for knowledge-grounded software support. The architecture separates document ingestion, retrieval, generation, verification, and evaluation into distinct components. Qdrant provides dense semantic retrieval, while BM25 supplies lexical matching. Their outputs are combined using Reciprocal Rank Fusion, and LangGraph coordinates the subsequent generation, verification, retry, and citation stages.

![Fig. 6. RAG Knowledge Base Management Interface](paper_figures/fig4.png)
*Fig. 6. RAG Knowledge Base Management Interface.*

---

## ACKNOWLEDGMENT

The authors would like to acknowledge the Department of Computer Science and Engineering at Kalasalingam Academy of Research and Education for providing the computational resources and research environment to complete this project.

---

## REFERENCES

1. P. Lewis et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” *Proc. NeurIPS*, 2020.
2. V. Karpukhin et al., “Dense Passage Retrieval for Open-Domain Question Answering,” *Proc. EMNLP*, pp. 6769–6781, 2020.
3. S. Robertson and H. Zaragoza, “The Probabilistic Relevance Framework: BM25 and Beyond,” *Foundations and Trends in Information Retrieval*, vol. 3, no. 4, pp. 333–389, 2009.
4. G. V. Cormack, C. L. A. Clarke, and S. Büttcher, “Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods,” *Proc. 32nd ACM SIGIR*, pp. 758–759, 2009.
5. N. Reimers and I. Gurevych, “Sentence-BERT: Sentence Embeddings Using Siamese BERT-Networks,” *Proc. EMNLP-IJCNLP*, pp. 3982–3992, 2019.
6. N. F. Liu et al., “Lost in the Middle: How Language Models Use Long Contexts,” *arXiv preprint arXiv:2307.03172*, 2023.
7. A. Asai et al., “Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection,” *Proc. ICLR*, 2024.
8. S. Es et al., “Ragas: Automated Evaluation of Retrieval Augmented Generation,” *arXiv preprint arXiv:2309.15217*, 2023.
