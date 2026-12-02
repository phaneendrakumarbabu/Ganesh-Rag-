export type KnowledgeMode = 'code' | 'paper';
export type ThemeMode = 'dark' | 'light' | 'system';
export type DensityMode = 'comfortable' | 'compact';

export type NavItem = 
  | 'dashboard'
  | 'repositories'
  | 'papers'
  | 'documentation'
  | 'chat'
  | 'arena'
  | 'search'
  | 'models'
  | 'evaluation'
  | 'settings';

export interface CollectionSummary {
  id: string;
  name: string;
  type: 'repository' | 'paper_corpus';
  docCount: number;
  chunkCount: number;
}

export interface HealthState {
  status: string;
  models_ready: boolean;
  qdrant: boolean;
  versions: Record<string, string>;
}

export interface ChunkContext {
  chunk_id: string;
  filepath?: string;
  paper_id?: string;
  filename?: string;
  repository_id?: string;
  collection_id?: string;
  source_archive?: string;
  start_line?: number;
  end_line?: number;
  page_number?: number;
  section?: string;
  symbol_name?: string;
  symbol_type?: string;
  source_type: 'code' | 'documentation' | 'openapi' | 'research_paper';
  rank_badge?: string;
  rerank_score?: number;
  dense_rank?: number;
  dense_score?: number;
  bm25_rank?: number;
  bm25_score?: number;
  rrf_score?: number;
  is_dependency_expansion?: boolean;
  content: string;
}

export interface RepositoryItem {
  repository_id: string;
  filename: string;
  total_chunks: number;
  owner?: string;
}

export interface PaperItem {
  paper_id: string;
  collection_id?: string;
  title: string;
  authors?: string[];
  year?: number;
  total_pages?: number;
  total_chunks?: number;
}

export interface RetrievalTraceEvent {
  query: string;
  collection_id: string;
  mode: string;
  dense_count: number;
  bm25_count: number;
  rrf_unique_count: number;
  rerank_candidate_count: number;
  final_count: number;
  dense_ms: number;
  bm25_ms: number;
  rrf_ms: number;
  rerank_ms: number;
  total_ms: number;
  insufficient_evidence: boolean;
  dense_weight?: number;
  bm25_weight?: number;
  intent_label?: string;
  tokens_before?: number;
  tokens_after?: number;
  hyde_applied?: boolean;
  dependency_expanded_count?: number;
}

export interface ChatSession {
  id: string;
  title: string;
  pinned: boolean;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface CitationTag {
  tag: string;
  status: 'pending' | 'verified';
  filepath?: string;
  start_line?: number;
  end_line?: number;
  paper_id?: string;
  page?: number;
  section?: string;
  chunk_id?: string;
  source_archive?: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  trace?: RetrievalTraceEvent;
  contexts?: ChunkContext[];
  citations?: CitationTag[];
  insufficient_evidence?: boolean;
  streaming?: boolean;
  timestamp?: string;
  metadata?: Record<string, any>;
}

export interface SearchResult {
  chunk_id: string;
  source_type: 'code' | 'documentation' | 'openapi' | 'research_paper';
  filepath?: string;
  paper_id?: string;
  filename?: string;
  start_line?: number;
  end_line?: number;
  page_number?: number;
  section?: string;
  symbol_name?: string;
  rank_badge?: string;
  rerank_score?: number;
  content: string;
}

export interface QACandidateItem {
  id: string;
  question: string;
  ground_truth: string;
  source_type: string;
  source_paper?: string;
  filepath?: string;
  page?: number;
  section?: string;
  expected_sources: string[];
  status: 'pending' | 'accepted' | 'edited' | 'rejected';
}

export interface MetricCI {
  mean: number;
  ci_lower: number;
  ci_upper: number;
}

export interface AblationRow {
  method: string;
  mrr: MetricCI;
  context_precision: MetricCI;
  faithfulness: number;
  citation_accuracy: number;
  p50_ms: number;
  p95_ms: number;
}

export interface AblationRun {
  run_id: string;
  timestamp: string;
  split: string;
  num_queries: number;
  config_hash: string;
  rows: AblationRow[];
}

export interface OllamaModelInfo {
  name: string;
  model: string;
  size?: number;
  parameter_size?: string;
  family?: string;
  quantization?: string;
  modified_at?: string;
}

export interface OllamaStatusResponse {
  is_online: boolean;
  active_model: string;
  provider: string;
  base_url: string;
  models: OllamaModelInfo[];
  context_config?: {
    num_ctx?: number;
  };
}

export interface ModelPullProgress {
  status: string;
  digest?: string;
  completed?: number;
  total?: number;
  speed_mbps?: number;
  eta_seconds?: number;
}

export interface PromptTemplate {
  id: string;
  name: string;
  version: number;
  description: string;
  system_prompt: string;
  model_family: string;
  is_preset: boolean;
  created_at?: string;
}

export interface ArenaModelResult {
  model: string;
  answer: string;
  ttft_ms: number;
  total_ms: number;
  token_count: number;
  tokens_per_sec: number;
  citations_count: number;
}

export interface ArenaQueryResponse {
  query: string;
  contexts: ChunkContext[];
  result_a: ArenaModelResult;
  result_b: ArenaModelResult;
}

export interface ArenaVote {
  timestamp: number;
  query: string;
  model_a: string;
  model_b: string;
  winner: 'model_a' | 'model_b' | 'tie';
  winning_model: string;
  comment?: string;
}

export interface ArenaStatsResponse {
  total_votes: number;
  model_stats: Record<string, { wins: number; losses: number; ties: number; total: number }>;
  recent_votes: ArenaVote[];
}

