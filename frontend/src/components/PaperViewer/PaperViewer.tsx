import React, { useState } from 'react';
import { Copy, Check, BookOpen } from 'lucide-react';

interface PaperViewerProps {
  paperId: string;
  title?: string;
  pageNumber?: number;
  section?: string;
  content: string;
}

export const PaperViewer: React.FC<PaperViewerProps> = ({
  paperId,
  title,
  pageNumber,
  section,
  content,
}) => {
  const [copied, setCopied] = useState(false);

  const citationString = `[Source: ${paperId}#Page=${pageNumber || 1}${section ? `, Section=${section}` : ''}]`;

  const handleCopyCitation = () => {
    navigator.clipboard.writeText(citationString);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="flex flex-col h-full border border-border rounded-lg bg-surface overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-raised border-b border-border text-xs">
        <div className="flex items-center gap-2 truncate">
          <BookOpen size={14} className="text-accent-paper shrink-0" />
          <span className="font-semibold text-text-main truncate font-mono">
            {paperId}
          </span>
          {pageNumber !== undefined && (
            <span className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-muted font-mono text-[11px]">
              Page {pageNumber}
            </span>
          )}
          {section && (
            <span className="px-1.5 py-0.5 rounded bg-accent-paper/10 text-accent-paper font-mono text-[11px] truncate">
              {section}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={handleCopyCitation}
          className="flex items-center gap-1 px-2 py-1 rounded hover:bg-surface border border-transparent hover:border-border text-text-muted hover:text-text-main transition-colors font-mono"
          title="Copy Citation"
        >
          {copied ? <Check size={12} className="text-success" /> : <Copy size={12} />}
          <span className="text-[11px]">{copied ? 'Copied' : 'Cite'}</span>
        </button>
      </div>

      {/* Title banner if available */}
      {title && (
        <div className="px-4 py-2 bg-surface/80 border-b border-border/50 text-xs text-text-muted italic">
          {title}
        </div>
      )}

      {/* Document Passage in Serif */}
      <div className="flex-1 overflow-auto p-6">
        <div className="max-w-2xl mx-auto space-y-4">
          <div className="border-l-2 border-accent-paper pl-4 py-1 bg-accent-paper/5 rounded-r">
            <div className="text-[11px] font-mono text-accent-paper uppercase tracking-wider mb-2 font-semibold">
              Verified Evidence Passage
            </div>
            <p className="font-serif text-sm leading-relaxed text-text-main whitespace-pre-wrap">
              {content}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
