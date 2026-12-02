import React, { useRef, useEffect } from 'react';
import { ArrowUp, Square, Code, FileText } from 'lucide-react';
import { KnowledgeMode } from '../../types';

interface ComposerProps {
  input: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isStreaming: boolean;
  onStop: () => void;
  mode: KnowledgeMode;
  onToggleMode: () => void;
  activeSource?: string;
}

export const Composer: React.FC<ComposerProps> = ({
  input,
  onChange,
  onSubmit,
  isStreaming,
  onStop,
  mode,
  onToggleMode,
  activeSource,
}) => {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Global '/' shortcut to focus composer
  useEffect(() => {
    const handleGlobalSlash = (e: KeyboardEvent) => {
      if (e.key === '/' && document.activeElement !== textareaRef.current) {
        if (!['INPUT', 'TEXTAREA'].includes((document.activeElement as HTMLElement)?.tagName)) {
          e.preventDefault();
          textareaRef.current?.focus();
        }
      }
    };
    window.addEventListener('keydown', handleGlobalSlash);
    return () => window.removeEventListener('keydown', handleGlobalSlash);
  }, []);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!isStreaming && input.trim()) {
        onSubmit();
      }
    }
  };

  return (
    <div className="relative border border-border bg-surface rounded-xl shadow-xs focus-within:ring-1 focus-within:ring-accent-code transition-all">
      <textarea
        ref={textareaRef}
        value={input}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={
          mode === 'code'
            ? 'Query AST symbols, implementations, or architectures (e.g., "Where is JWT auth verified?")...'
            : 'Query research papers, methodologies, or equations (e.g., "What are dense retrieval limits?")...'
        }
        rows={2}
        className="w-full bg-transparent px-3.5 py-2.5 text-xs text-text-main placeholder:text-text-faint resize-none focus:outline-none leading-relaxed font-sans"
        aria-label="Ask technical documentation or research assistant"
      />

      <div className="flex items-center justify-between px-3 py-1.5 border-t border-border/40 bg-raised/30 rounded-b-xl">
        {/* Mode Selector Tag & Source */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onToggleMode}
            className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono border transition-colors ${
              mode === 'code'
                ? 'border-accent-code/40 bg-accent-code/10 text-accent-code'
                : 'border-accent-paper/40 bg-accent-paper/10 text-accent-paper'
            }`}
            title="Toggle Technical / Research mode"
          >
            {mode === 'code' ? <Code size={12} /> : <FileText size={12} />}
            <span>{mode === 'code' ? 'Code Mode' : 'Research Mode'}</span>
          </button>
          {activeSource && (
            <span className="text-[10px] font-mono text-accent-code bg-accent-code/10 border border-accent-code/20 px-2 py-0.5 rounded truncate max-w-[180px]">
              Source: {activeSource}
            </span>
          )}
          <span className="text-[10px] font-mono text-text-faint hidden sm:inline">
            Press / to focus · Enter to send
          </span>
        </div>

        {/* Action Button */}
        <div>
          {isStreaming ? (
            <button
              type="button"
              onClick={onStop}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-danger/10 border border-danger/30 text-danger hover:bg-danger/20 text-xs font-mono transition-colors"
              aria-label="Stop generation"
            >
              <Square size={12} className="fill-current" />
              <span>Stop</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={onSubmit}
              disabled={!input.trim()}
              className="p-1.5 rounded bg-accent-code text-surface hover:opacity-90 disabled:opacity-30 disabled:cursor-not-allowed transition-all"
              aria-label="Send query"
            >
              <ArrowUp size={14} className="stroke-[2.5]" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
