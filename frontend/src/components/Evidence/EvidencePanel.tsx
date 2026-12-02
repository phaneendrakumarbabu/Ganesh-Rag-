import React, { useState, useEffect } from 'react';
import { ChunkContext, RetrievalTraceEvent, CitationTag } from '../../types';
import { CodeViewer } from '../CodeViewer/CodeViewer';
import { PaperViewer } from '../PaperViewer/PaperViewer';
import { RetrievalTrace } from '../RetrievalTrace/RetrievalTrace';
import { X, Layers, FileCode, FileText, FolderArchive } from 'lucide-react';

interface EvidencePanelProps {
  isOpen: boolean;
  onClose: () => void;
  activeContext?: ChunkContext;
  activeCitation?: CitationTag;
  contexts: ChunkContext[];
  trace?: RetrievalTraceEvent;
  onSelectContext: (ctx: ChunkContext) => void;
}

export const EvidencePanel: React.FC<EvidencePanelProps> = ({
  isOpen,
  onClose,
  activeContext,
  activeCitation,
  contexts,
  trace,
  onSelectContext,
}) => {
  const [activeTab, setActiveTab] = useState<'source' | 'trace'>('source');

  // Keyboard navigation: Esc to close, [ ] to navigate contexts
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === '[') {
        const currIdx = contexts.findIndex((c) => c.chunk_id === activeContext?.chunk_id);
        if (currIdx > 0) {
          onSelectContext(contexts[currIdx - 1]);
        }
      } else if (e.key === ']') {
        const currIdx = contexts.findIndex((c) => c.chunk_id === activeContext?.chunk_id);
        if (currIdx >= 0 && currIdx < contexts.length - 1) {
          onSelectContext(contexts[currIdx + 1]);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, activeContext, contexts, onClose, onSelectContext]);

  if (!isOpen) return null;

  const currentCtx = activeContext || (contexts.length > 0 ? contexts[0] : null);
  const isPaper = currentCtx?.source_type === 'research_paper' || Boolean(currentCtx?.paper_id);

  return (
    <div
      role="region"
      aria-label="Evidence & Provenance Panel"
      className="flex flex-col h-full bg-surface border-l border-border shadow-xl z-20 overflow-hidden"
    >
      {/* Panel Header & Tabs */}
      <div className="flex items-center justify-between px-3 py-2 bg-raised border-b border-border">
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setActiveTab('source')}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-mono transition-colors ${
              activeTab === 'source'
                ? 'bg-surface text-text-main font-semibold shadow-sm border border-border'
                : 'text-text-muted hover:text-text-main'
            }`}
          >
            {isPaper ? <FileText size={13} /> : <FileCode size={13} />}
            <span>Source Evidence</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('trace')}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-mono transition-colors ${
              activeTab === 'trace'
                ? 'bg-surface text-text-main font-semibold shadow-sm border border-border'
                : 'text-text-muted hover:text-text-main'
            }`}
          >
            <Layers size={13} />
            <span>Trace Funnel</span>
          </button>
        </div>

        <div className="flex items-center gap-1">
          <span className="text-[10px] font-mono text-text-faint hidden sm:inline mr-2">
            [ / ] prev/next · Esc close
          </span>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded hover:bg-surface text-text-muted hover:text-text-main transition-colors"
            title="Close Panel (Esc)"
            aria-label="Close Evidence Panel"
          >
            <X size={15} />
          </button>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 overflow-hidden p-3 flex flex-col min-h-0">
        {activeTab === 'trace' ? (
          <div className="overflow-auto h-full">
            <RetrievalTrace
              trace={trace}
              contexts={contexts}
              onSelectChunk={(c) => {
                onSelectContext(c);
                setActiveTab('source');
              }}
              selectedChunkId={currentCtx?.chunk_id}
            />
          </div>
        ) : (
          <div className="flex flex-col h-full gap-2">
            {/* Context Selector Bar if multiple contexts */}
            {contexts.length > 1 && (
              <div className="flex items-center justify-between px-2 py-1 bg-raised rounded border border-border text-[11px] font-mono">
                <span className="text-text-muted">
                  Candidate {contexts.findIndex((c) => c.chunk_id === currentCtx?.chunk_id) + 1} of{' '}
                  {contexts.length}
                </span>
                <div className="flex items-center gap-1">
                  {contexts.map((c, i) => (
                    <button
                      key={c.chunk_id || i}
                      onClick={() => onSelectContext(c)}
                      className={`w-5 h-5 rounded flex items-center justify-center text-[10px] ${
                        c.chunk_id === currentCtx?.chunk_id
                          ? 'bg-accent-code text-surface font-bold'
                          : 'bg-surface hover:bg-border text-text-muted'
                      }`}
                    >
                      {i + 1}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Source Archive Provenance Banner */}
            {currentCtx && (
              <div className="flex items-center justify-between px-2.5 py-1.5 bg-raised/70 rounded border border-border text-[11px] font-mono shrink-0">
                <div className="flex items-center gap-1.5 text-accent-code truncate">
                  <FolderArchive size={12} className="shrink-0" />
                  <span className="text-text-muted">Archive:</span>
                  <strong className="text-text-main font-semibold truncate">
                    {currentCtx.source_archive || currentCtx.repository_id || 'Uploaded Source'}
                  </strong>
                </div>
                {currentCtx.filepath && (
                  <span className="text-text-muted text-[10px] truncate max-w-[200px]" title={currentCtx.filepath}>
                    {currentCtx.filepath}
                  </span>
                )}
              </div>
            )}

            {/* Viewer Component */}
            <div className="flex-1 overflow-hidden">
              {currentCtx ? (
                isPaper ? (
                  <PaperViewer
                    paperId={currentCtx.paper_id || currentCtx.filename || 'research_paper'}
                    title={currentCtx.filename}
                    pageNumber={currentCtx.page_number}
                    section={currentCtx.section}
                    content={currentCtx.content}
                  />
                ) : (
                  <CodeViewer
                    filepath={currentCtx.filepath || currentCtx.filename || 'source.code'}
                    content={currentCtx.content}
                    startLine={currentCtx.start_line || 1}
                    endLine={currentCtx.end_line}
                    highlightStart={activeCitation?.start_line || currentCtx.start_line}
                    highlightEnd={activeCitation?.end_line || currentCtx.end_line}
                    symbolName={currentCtx.symbol_name}
                  />
                )
              ) : (
                <div className="flex items-center justify-center h-full text-xs font-mono text-text-muted">
                  No active source context selected.
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
