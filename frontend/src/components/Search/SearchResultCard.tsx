import React from 'react';
import { SearchResult } from '../../types';
import { FileCode, FileText, ArrowRight } from 'lucide-react';
import { Badge } from '../ui/Badge';

interface SearchResultCardProps {
  result: SearchResult;
  onSelect: (result: SearchResult) => void;
}

export const SearchResultCard: React.FC<SearchResultCardProps> = ({
  result,
  onSelect,
}) => {
  const isPaper = result.source_type === 'research_paper' || Boolean(result.paper_id);
  const score = result.rerank_score ?? 0;

  return (
    <div
      onClick={() => onSelect(result)}
      className="p-3.5 bg-surface border border-border hover:border-border-strong rounded-lg cursor-pointer transition-all hover:shadow-sm space-y-2 group"
    >
      <div className="flex items-center justify-between text-xs font-mono">
        <div className="flex items-center gap-2 truncate max-w-[75%]">
          {isPaper ? (
            <FileText size={14} className="text-accent-paper shrink-0" />
          ) : (
            <FileCode size={14} className="text-accent-code shrink-0" />
          )}
          <span className="font-semibold text-text-main truncate">
            {result.filepath || result.paper_id || result.filename}
          </span>
          {result.start_line !== undefined && result.end_line !== undefined && (
            <span className="text-text-muted text-[11px]">
              #L{result.start_line}-{result.end_line}
            </span>
          )}
          {result.page_number !== undefined && (
            <span className="text-text-muted text-[11px]">
              Page {result.page_number}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {result.rank_badge && <Badge variant="rrf">{result.rank_badge}</Badge>}
          <span className="text-text-muted text-[11px]">
            Score: <strong className="text-text-main">{score.toFixed(3)}</strong>
          </span>
          <ArrowRight
            size={12}
            className="text-text-faint group-hover:text-text-main transition-colors ml-1"
          />
        </div>
      </div>

      {/* Symbol / Section Tag */}
      {(result.symbol_name || result.section) && (
        <div className="flex items-center gap-2 text-[11px] font-mono text-text-faint">
          <span>Target:</span>
          <span className="px-1.5 py-0.5 rounded bg-raised border border-border text-text-muted">
            {result.symbol_name || result.section}
          </span>
        </div>
      )}

      {/* Snippet */}
      <pre className="text-xs font-mono text-text-muted bg-raised/70 p-2.5 rounded max-h-24 overflow-hidden whitespace-pre-wrap leading-relaxed">
        {result.content.slice(0, 240)}
        {result.content.length > 240 ? '...' : ''}
      </pre>
    </div>
  );
};
