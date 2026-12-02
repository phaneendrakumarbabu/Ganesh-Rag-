import React, { useState } from 'react';
import { RetrievalTraceEvent, ChunkContext } from '../../types';
import { ChevronDown, ChevronRight, Layers, Clock } from 'lucide-react';
import { Badge } from '../ui/Badge';

interface RetrievalTraceProps {
  trace?: RetrievalTraceEvent;
  contexts?: ChunkContext[];
  onSelectChunk?: (chunk: ChunkContext) => void;
  selectedChunkId?: string;
}

export const RetrievalTrace: React.FC<RetrievalTraceProps> = ({
  trace,
  contexts = [],
  onSelectChunk,
  selectedChunkId,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!trace) {
    return (
      <div className="p-3 bg-surface border border-border rounded text-xs text-text-muted font-mono">
        No retrieval trace recorded for this interaction.
      </div>
    );
  }

  return (
    <div className="border border-border rounded-lg bg-surface overflow-hidden text-xs font-mono">
      {/* Funnel Pipeline Header */}
      <div className="p-3 bg-raised border-b border-border space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Layers size={14} className="text-accent-code" />
            <span className="font-semibold text-text-main">
              Retrieval Funnel Trace
            </span>
            <Badge variant="rrf">{trace.mode}</Badge>
          </div>
          <div className="flex items-center gap-1.5 text-text-muted text-[11px]">
            <Clock size={12} />
            <span>Total: {(trace.total_ms ?? 0).toFixed(1)} ms</span>
          </div>
        </div>

        {/* Funnel Stage Metric Chips */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
          <div className="p-2 bg-surface rounded border border-border">
            <div className="flex items-center justify-between text-[11px] text-text-muted">
              <span>Dense HNSW</span>
              <span className="text-dense font-semibold">{(trace.dense_ms ?? 0).toFixed(1)} ms</span>
            </div>
            <div className="text-sm font-bold text-text-main mt-0.5">
              {trace.dense_count ?? 0} items
            </div>
          </div>

          <div className="p-2 bg-surface rounded border border-border">
            <div className="flex items-center justify-between text-[11px] text-text-muted">
              <span>Lexical BM25</span>
              <span className="text-bm25 font-semibold">{(trace.bm25_ms ?? 0).toFixed(1)} ms</span>
            </div>
            <div className="text-sm font-bold text-text-main mt-0.5">
              {trace.bm25_count ?? 0} items
            </div>
          </div>

          <div className="p-2 bg-surface rounded border border-border">
            <div className="flex items-center justify-between text-[11px] text-text-muted">
              <span>RRF (k=60)</span>
              <span className="text-text-muted font-semibold">{(trace.rrf_ms ?? 0).toFixed(2)} ms</span>
            </div>
            <div className="text-sm font-bold text-text-main mt-0.5">
              {trace.rrf_unique_count ?? 0} unique
            </div>
          </div>

          <div className="p-2 bg-surface rounded border border-border">
            <div className="flex items-center justify-between text-[11px] text-text-muted">
              <span>Cross-Encoder</span>
              <span className="text-rerank font-semibold">{(trace.rerank_ms ?? 0).toFixed(1)} ms</span>
            </div>
            <div className="text-sm font-bold text-text-main mt-0.5">
              {trace.final_count ?? 0} passed
            </div>
          </div>
        </div>
      </div>

      {/* Expandable Candidates Table */}
      {contexts.length > 0 && (
        <div>
          <button
            type="button"
            onClick={() => setIsExpanded(!isExpanded)}
            className="w-full px-3 py-2 flex items-center justify-between bg-surface hover:bg-raised text-text-muted hover:text-text-main transition-colors text-[11px]"
          >
            <span>Final Selected Contexts ({contexts.length})</span>
            {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>

          {isExpanded && (
            <div className="divide-y divide-border border-t border-border">
              {contexts.map((ctx, idx) => {
                const isSelected = selectedChunkId === ctx.chunk_id;
                const score = ctx.rerank_score ?? 0;
                const scorePercent = Math.max(0, Math.min(100, Math.round(score * 100)));

                return (
                  <div
                    key={ctx.chunk_id || idx}
                    onClick={() => onSelectChunk?.(ctx)}
                    className={`p-2.5 cursor-pointer transition-colors ${
                      isSelected
                        ? 'bg-accent-code/10 border-l-2 border-accent-code'
                        : 'hover:bg-raised'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <div className="flex items-center gap-1.5 truncate max-w-[70%]">
                        <span className="text-text-faint">#{idx + 1}</span>
                        {ctx.rank_badge && (
                          <span className="px-1 py-0.2 rounded bg-raised border border-border text-[10px] text-text-muted">
                            {ctx.rank_badge}
                          </span>
                        )}
                        <span className="font-semibold text-text-main truncate">
                          {ctx.filepath || ctx.paper_id || ctx.filename}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 text-[11px]">
                        <span className="text-text-muted">Score: {score.toFixed(3)}</span>
                        <div className="w-12 h-1.5 bg-raised rounded-full overflow-hidden border border-border">
                          <div
                            className="h-full bg-rerank rounded-full"
                            style={{ width: `${scorePercent}%` }}
                          />
                        </div>
                      </div>
                    </div>
                    <div className="text-[11px] text-text-muted truncate">
                      {ctx.content.slice(0, 120)}...
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
