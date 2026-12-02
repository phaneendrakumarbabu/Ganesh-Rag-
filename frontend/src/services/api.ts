import {
  HealthState,
  RetrievalTraceEvent,
  ChunkContext,
  CitationTag,
  SearchResult,
  AblationRun,
  KnowledgeMode,
  OllamaStatusResponse,
  PromptTemplate,
  ArenaQueryResponse,
  ArenaVote,
  ArenaStatsResponse,
  ModelPullProgress,
  ChatSession,
  RepositoryItem,
  PaperItem,
} from '../types';

export interface QueryStreamCallbacks {
  onTrace?: (trace: RetrievalTraceEvent) => void;
  onContexts?: (contexts: ChunkContext[]) => void;
  onToken?: (token: string) => void;
  onCitation?: (citation: CitationTag) => void;
  onRepair?: (info: any) => void;
  onDone?: (metrics: any) => void;
  onError?: (err: Error) => void;
}

export async function fetchHealth(): Promise<HealthState> {
  const res = await fetch('/api/health');
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

export async function fastSearch(
  query: string,
  collectionId: string = 'default',
  mode: string = 'hybrid',
  topK: number = 10
): Promise<SearchResult[]> {
  const res = await fetch('/api/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      collection_id: collectionId,
      mode,
      top_k: topK,
    }),
  });

  if (!res.ok) throw new Error('Search request failed');
  const data = await res.json();
  return data.candidates || [];
}

export async function streamQuery(
  query: string,
  collectionId: string = 'default',
  mode: KnowledgeMode = 'code',
  callbacks: QueryStreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch('/api/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      collection_id: collectionId,
      mode: mode === 'code' ? 'hybrid' : 'hybrid',
      top_k: 5,
    }),
    signal,
  });

  if (!res.ok) {
    throw new Error(`Query failed: ${res.statusText}`);
  }

  if (!res.body) {
    throw new Error('Response body is null');
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop() || '';

      for (const rawEvent of events) {
        if (!rawEvent.trim()) continue;

        let eventType = 'message';
        let dataStr = '';

        const lines = rawEvent.split('\n');
        for (const line of lines) {
          if (line.startsWith('event: ')) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith('data: ')) {
            dataStr = line.slice(6).trim();
          }
        }

        if (!dataStr) continue;

        try {
          const parsed = JSON.parse(dataStr);
          if (eventType === 'trace') {
            callbacks.onTrace?.(parsed);
          } else if (eventType === 'contexts') {
            callbacks.onContexts?.(parsed);
          } else if (eventType === 'token') {
            callbacks.onToken?.(typeof parsed === 'string' ? parsed : parsed.text || '');
          } else if (eventType === 'citation') {
            callbacks.onCitation?.(parsed);
          } else if (eventType === 'repair') {
            callbacks.onRepair?.(parsed);
          } else if (eventType === 'done') {
            callbacks.onDone?.(parsed);
          } else if (eventType === 'error') {
            callbacks.onError?.(new Error(parsed.detail || 'Streaming error'));
          }
        } catch {
          // Plain text fallback
          if (eventType === 'token') {
            callbacks.onToken?.(dataStr);
          }
        }
      }
    }
  } catch (err: any) {
    if (err.name !== 'AbortError') {
      callbacks.onError?.(err);
    }
  }
}

export async function fetchEvaluations(): Promise<{ runs: AblationRun[] }> {
  const res = await fetch('/api/evaluation');
  if (!res.ok) return { runs: [] };
  return res.json();
}

export async function triggerAblation(split: string = 'validation'): Promise<AblationRun> {
  const res = await fetch('/api/evaluation/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ split, top_k: 5 }),
  });
  if (!res.ok) throw new Error('Failed to run ablation');
  return res.json();
}

export async function fetchOllamaModels(): Promise<OllamaStatusResponse> {
  const res = await fetch('/api/models/ollama');
  if (!res.ok) {
    throw new Error('Failed to fetch Ollama models');
  }
  return res.json();
}

export async function switchOllamaModel(
  model: string
): Promise<{ status: string; active_model: string; message: string }> {
  const res = await fetch('/api/models/ollama/switch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to switch model' }));
    throw new Error(err.detail || 'Failed to switch model');
  }
  return res.json();
}

export async function deleteOllamaModel(modelName: string): Promise<void> {
  const res = await fetch(`/api/models/${encodeURIComponent(modelName)}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to delete model' }));
    throw new Error(err.detail || 'Failed to delete model');
  }
}

export async function fetchContextConfig(): Promise<{
  active_model: string;
  current_num_ctx: number;
  configs: Record<string, { num_ctx: number }>;
}> {
  const res = await fetch('/api/models/context');
  if (!res.ok) throw new Error('Failed to fetch context configuration');
  return res.json();
}

export async function updateContextConfig(
  model: string,
  num_ctx: number
): Promise<{ status: string; num_ctx: number }> {
  const res = await fetch('/api/models/context', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model, num_ctx }),
  });
  if (!res.ok) throw new Error('Failed to update context configuration');
  return res.json();
}

export async function streamModelPull(
  model: string,
  callbacks: {
    onProgress: (progress: ModelPullProgress) => void;
    onDone: (result: { status: string; model: string }) => void;
    onError: (err: Error) => void;
  },
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch('/api/models/pull', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model }),
    signal,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to initiate pull' }));
    throw new Error(err.detail || 'Failed to initiate model pull');
  }

  if (!res.body) throw new Error('Response body is null');

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop() || '';

      for (const rawEvent of events) {
        if (!rawEvent.trim()) continue;
        let eventType = 'progress';
        let dataStr = '';

        const lines = rawEvent.split('\n');
        for (const line of lines) {
          if (line.startsWith('event: ')) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith('data: ')) {
            dataStr = line.slice(6).trim();
          }
        }

        try {
          const parsed = JSON.parse(dataStr);
          if (eventType === 'progress') {
            callbacks.onProgress(parsed);
          } else if (eventType === 'done') {
            callbacks.onDone(parsed);
          } else if (eventType === 'error') {
            callbacks.onError(new Error(parsed.error || 'Pull error'));
          }
        } catch {
          // Ignore partial parse
        }
      }
    }
  } catch (err: any) {
    if (err.name !== 'AbortError') {
      callbacks.onError(err);
    }
  }
}

export async function fetchTemplates(): Promise<PromptTemplate[]> {
  const res = await fetch('/api/templates');
  if (!res.ok) throw new Error('Failed to fetch prompt templates');
  return res.json();
}

export async function createTemplate(template: {
  name: string;
  description: string;
  system_prompt: string;
  model_family?: string;
}): Promise<PromptTemplate> {
  const res = await fetch('/api/templates', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(template),
  });
  if (!res.ok) throw new Error('Failed to create prompt template');
  return res.json();
}

export async function duplicateTemplate(templateId: string): Promise<PromptTemplate> {
  const res = await fetch(`/api/templates/${encodeURIComponent(templateId)}/duplicate`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to duplicate prompt template');
  return res.json();
}

export async function deleteTemplate(templateId: string): Promise<void> {
  const res = await fetch(`/api/templates/${encodeURIComponent(templateId)}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete prompt template');
}

export async function runArenaQuery(req: {
  query: string;
  model_a: string;
  model_b: string;
  collection_id?: string;
  mode?: string;
  top_k?: number;
  num_ctx?: number;
}): Promise<ArenaQueryResponse> {
  const res = await fetch('/api/query/arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Arena execution failed' }));
    throw new Error(err.detail || 'Arena execution failed');
  }
  return res.json();
}

export async function recordArenaVote(vote: {
  query: string;
  model_a: string;
  model_b: string;
  winner: ArenaVote['winner'];
  comment?: string;
}): Promise<void> {
  const res = await fetch('/api/query/arena/vote', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(vote),
  });
  if (!res.ok) throw new Error('Failed to record arena vote');
}

export async function fetchArenaVotes(): Promise<ArenaStatsResponse> {
  const res = await fetch('/api/query/arena/votes');
  if (!res.ok) throw new Error('Failed to fetch arena votes');
  return res.json();
}

export async function fetchSessions(): Promise<ChatSession[]> {
  const res = await fetch('/api/sessions');
  if (!res.ok) throw new Error('Failed to fetch sessions');
  return res.json();
}

export async function createSession(title?: string): Promise<ChatSession> {
  const res = await fetch('/api/sessions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: title || 'New Research Chat' }),
  });
  if (!res.ok) throw new Error('Failed to create session');
  return res.json();
}

export async function fetchSessionDetail(sessionId: string): Promise<{ session: ChatSession; messages: any[] }> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`);
  if (!res.ok) throw new Error('Failed to fetch session detail');
  return res.json();
}

export async function updateSession(
  sessionId: string,
  updates: { title?: string; pinned?: boolean }
): Promise<ChatSession> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  });
  if (!res.ok) throw new Error('Failed to update session');
  return res.json();
}

export async function deleteSession(sessionId: string): Promise<void> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete session');
}

export async function addSessionMessage(
  sessionId: string,
  message: {
    role: string;
    content: string;
    citations?: any[];
    trace?: any;
    contexts?: any[];
    metadata?: any;
  }
): Promise<any> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(message),
  });
  if (!res.ok) throw new Error('Failed to add message to session');
  return res.json();
}

export function downloadSessionExport(sessionId: string, format: 'markdown' | 'latex' | 'json'): void {
  const url = `/api/sessions/${encodeURIComponent(sessionId)}/export?format=${format}`;
  const a = document.createElement('a');
  a.href = url;
  a.download = `${sessionId}.${format === 'latex' ? 'tex' : format === 'markdown' ? 'md' : 'json'}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

export async function fetchRepositories(): Promise<RepositoryItem[]> {
  try {
    const res = await fetch('/api/repositories');
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function fetchPapers(): Promise<PaperItem[]> {
  try {
    const res = await fetch('/api/papers');
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}


