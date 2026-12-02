import React, { useState } from 'react';
import { CitationTag, ChunkContext } from '../../types';
import { Check, Loader2, FileCode, FileText, FolderArchive } from 'lucide-react';

interface CitationChipProps {
  citation: CitationTag;
  context?: ChunkContext;
  onSelect?: (citation: CitationTag, context?: ChunkContext) => void;
  isActive?: boolean;
}

export const CitationChip: React.FC<CitationChipProps> = ({
  citation,
  context,
  onSelect,
  isActive = false,
}) => {
  const [showTooltip, setShowTooltip] = useState(false);
  const isPaper = Boolean(citation.paper_id || (citation.page !== undefined));
  const isVerified = citation.status === 'verified';
  const archiveName = citation.source_archive || context?.source_archive || context?.repository_id || context?.collection_id;

  // Format compact label: "service.py#L20-57" or "paper_001.pdf#p.4"
  const label = (() => {
    if (citation.filepath) {
      const parts = citation.filepath.split('/');
      const filename = parts[parts.length - 1];
      if (citation.start_line && citation.end_line) {
        return `${filename}#L${citation.start_line}-${citation.end_line}`;
      }
      return filename;
    }
    if (citation.paper_id) {
      const p = citation.page ? ` p.${citation.page}` : '';
      const s = citation.section ? ` · ${citation.section}` : '';
      return `${citation.paper_id}${p}${s}`;
    }
    return (citation?.tag || '').replace(/^\[Source:\s*/, '').replace(/\]$/, '');
  })();

  const previewSnippet = typeof context?.content === 'string'
    ? context.content.split('\n').slice(0, 6).join('\n')
    : 'Evidence context from indexed source.';

  return (
    <span className="relative inline-block my-0.5 mx-1 align-baseline">
      <button
        type="button"
        onClick={() => onSelect?.(citation, context)}
        onMouseEnter={() => setShowTooltip(true)}
        onMouseLeave={() => setShowTooltip(false)}
        onFocus={() => setShowTooltip(true)}
        onBlur={() => setShowTooltip(false)}
        className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-mono transition-all border ${
          isActive
            ? 'ring-2 ring-accent-code border-transparent'
            : isPaper
            ? 'border-accent-paper/40 bg-accent-paper/10 text-accent-paper hover:bg-accent-paper/20'
            : 'border-accent-code/40 bg-accent-code/10 text-accent-code hover:bg-accent-code/20'
        }`}
        aria-label={`Citation: ${label}`}
      >
        {isPaper ? (
          <FileText size={11} className="opacity-75" />
        ) : (
          <FileCode size={11} className="opacity-75" />
        )}
        <span className="truncate max-w-[180px]">{label}</span>
        {isVerified ? (
          <span title="Verified Citation"><Check size={11} className="text-success stroke-[2.5]" /></span>
        ) : (
          <span title="Verifying citation..."><Loader2 size={11} className="animate-spin text-warn opacity-70" /></span>
        )}
      </button>

      {/* "Why this chunk?" Hover & Provenance Popover */}
      {showTooltip && (
        <div
          role="tooltip"
          className="absolute z-50 bottom-full left-0 mb-2 w-96 p-3 bg-surface border border-border-strong rounded-lg shadow-2xl text-left pointer-events-none space-y-2 font-mono text-[11px]"
        >
          <div className="flex items-center justify-between pb-1.5 border-b border-border text-text-muted">
            <span className="font-bold text-text-main truncate max-w-[240px]">{label}</span>
            <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${isVerified ? 'bg-success/15 text-success' : 'bg-warn/15 text-warn'}`}>
              {isVerified ? 'Verified' : 'Pending'}
            </span>
          </div>

          {/* Source Archive & File Path Provenance */}
          <div className="space-y-1 bg-raised/50 p-2 rounded border border-border/50 text-[10px]">
            {archiveName && (
              <div className="flex items-center gap-1.5 text-accent-code">
                <FolderArchive size={11} className="shrink-0" />
                <span>Archive: <strong className="font-semibold text-text-main">{archiveName}</strong></span>
              </div>
            )}
            {citation.filepath && (
              <div className="text-text-muted truncate">
                File: <span className="text-text-main">{citation.filepath}</span>
                {citation.start_line && citation.end_line && (
                  <span className="text-accent-code font-semibold ml-1">#L{citation.start_line}-L{citation.end_line}</span>
                )}
              </div>
            )}
          </div>

          {/* "Why this chunk?" Metrics Grid */}
          <div className="p-2 bg-raised/80 rounded border border-border/60 space-y-1.5 text-[10px]">
            <div className="text-[10px] font-bold text-text-main flex items-center justify-between">
              <span>Why this chunk?</span>
              {context?.is_dependency_expansion && (
                <span className="px-1.5 py-0.2 bg-accent-code/15 text-accent-code rounded text-[9px]">
                  via dependency expansion
                </span>
              )}
            </div>

            <div className="grid grid-cols-2 gap-x-2 gap-y-1 text-text-muted pt-1 border-t border-border/40">
              <div>
                Dense Rank:{' '}
                <span className="text-text-main font-semibold">
                  {context?.dense_rank ? `#${context.dense_rank}` : 'N/A'}
                </span>{' '}
                {typeof context?.dense_score === 'number' && !isNaN(context.dense_score) && (
                  <span className="text-text-faint">({context.dense_score.toFixed(3)})</span>
                )}
              </div>
              <div>
                BM25 Rank:{' '}
                <span className="text-text-main font-semibold">
                  {context?.bm25_rank ? `#${context.bm25_rank}` : 'N/A'}
                </span>
              </div>
              <div>
                RRF Score:{' '}
                <span className="text-accent-code font-semibold">
                  {typeof context?.rrf_score === 'number' && !isNaN(context.rrf_score)
                    ? context.rrf_score.toFixed(4)
                    : (context?.rank_badge || 'N/A')}
                </span>
              </div>
              <div>
                Reranker Score:{' '}
                <span className={`font-semibold ${typeof context?.rerank_score === 'number' && context.rerank_score >= 0.8 ? 'text-success' : 'text-text-main'}`}>
                  {typeof context?.rerank_score === 'number' && !isNaN(context.rerank_score)
                    ? context.rerank_score.toFixed(3)
                    : 'N/A'}
                </span>
              </div>
            </div>
          </div>

          <pre className="text-[10px] text-text-muted bg-raised p-2 rounded max-h-24 overflow-hidden whitespace-pre-wrap leading-relaxed border border-border/30">
            {previewSnippet}
          </pre>
        </div>
      )}
    </span>
  );
};
