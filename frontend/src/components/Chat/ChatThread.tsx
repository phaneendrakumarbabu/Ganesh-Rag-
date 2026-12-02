import React from 'react';
import { ChatMessage, CitationTag, ChunkContext } from '../../types';
import { AnswerStream } from './AnswerStream';
import { MetricsPill } from './MetricsPill';
import { User, Sparkles, Clock, Layers, FolderArchive } from 'lucide-react';

interface ChatThreadProps {
  messages: ChatMessage[];
  onSelectCitation?: (cit: CitationTag, ctx?: ChunkContext) => void;
  onOpenTrace?: (msg: ChatMessage) => void;
  activeCitationTag?: string;
  onSelectPrompt?: (prompt: string) => void;
}

export const ChatThread: React.FC<ChatThreadProps> = ({
  messages,
  onSelectCitation,
  onOpenTrace,
  activeCitationTag,
  onSelectPrompt,
}) => {
  if (messages.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-8 text-center space-y-5 min-h-[360px] my-auto">
        <div className="p-3.5 bg-raised border border-border rounded-xl shadow-sm">
          <Sparkles size={28} className="text-accent-code" />
        </div>
        <div className="space-y-1.5 max-w-md">
          <h2 className="text-base font-semibold font-mono text-text-main">
            Provenance Instrument Chat
          </h2>
          <p className="text-xs text-text-muted leading-relaxed">
            Ask technical or research questions grounded strictly in indexed code and papers.
            Every claim is accompanied by verifiable, clickable line or page citations.
          </p>
        </div>

        {/* Example prompts */}
        <div className="flex flex-col gap-2 w-full max-w-lg text-left font-mono text-xs pt-3">
          <span className="text-[11px] font-semibold text-text-faint uppercase tracking-wider">
            Quick Starter Queries
          </span>
          <button
            type="button"
            onClick={() =>
              onSelectPrompt?.('Where is JWT authentication verified in the codebase?')
            }
            className="p-3 rounded-lg border border-border bg-surface hover:bg-raised text-text-muted hover:text-text-main hover:border-accent-code/50 transition-all text-left shadow-xs flex items-center justify-between group"
          >
            <span>"Where is JWT authentication verified in the codebase?"</span>
            <span className="text-[10px] text-text-faint group-hover:text-accent-code">Technical Mode &rarr;</span>
          </button>
          <button
            type="button"
            onClick={() =>
              onSelectPrompt?.('What limitations of dense retrieval are discussed in the indexed papers?')
            }
            className="p-3 rounded-lg border border-border bg-surface hover:bg-raised text-text-muted hover:text-text-main hover:border-accent-paper/50 transition-all text-left shadow-xs flex items-center justify-between group"
          >
            <span>"What limitations of dense retrieval are discussed in the indexed papers?"</span>
            <span className="text-[10px] text-text-faint group-hover:text-accent-paper">Research Mode &rarr;</span>
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-4 md:p-6 min-h-0">
      <div className="max-w-3xl mx-auto w-full space-y-6">
        {messages.map((msg) => {
          const isUser = msg.role === 'user';

          if (isUser) {
            return (
              <div key={msg.id} className="flex justify-end items-start gap-2.5">
                <div className="max-w-[80%] bg-accent-code/15 text-text-main border border-accent-code/30 rounded-2xl rounded-tr-xs px-4 py-3 text-xs leading-relaxed shadow-xs">
                  <div className="whitespace-pre-wrap font-sans">{msg.content}</div>
                </div>
                <div className="w-7 h-7 rounded-full bg-raised border border-border flex items-center justify-center shrink-0 mt-0.5">
                  <User size={13} className="text-text-muted" />
                </div>
              </div>
            );
          }

          // Determine source archive or paper for this assistant response
          const sourceArchive =
            msg.contexts?.[0]?.source_archive ||
            msg.contexts?.[0]?.repository_id ||
            msg.citations?.[0]?.source_archive ||
            (msg.trace?.collection_id && msg.trace.collection_id !== 'all' && msg.trace.collection_id !== 'default'
              ? msg.trace.collection_id
              : undefined);

          // Get unique file names cited
          const citedFiles = Array.from(
            new Set(
              (msg.contexts || [])
                .map((c) => c.filename || (c.filepath ? c.filepath.split('/').pop() : undefined))
                .filter(Boolean)
            )
          ).slice(0, 3);

          return (
            <div key={msg.id} className="flex justify-start items-start gap-2.5">
              <div className="w-7 h-7 rounded-full bg-accent-code/10 border border-accent-code/30 flex items-center justify-center shrink-0 mt-0.5">
                <Sparkles size={13} className="text-accent-code" />
              </div>

              <div className="flex-1 max-w-[92%] bg-surface border border-border rounded-2xl rounded-tl-xs p-4 shadow-sm space-y-3 min-w-0">
                {/* Header with Source Archive and Retrieval Stats */}
                <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-border/50 text-[11px] font-mono">
                  <div className="flex flex-wrap items-center gap-2 text-text-muted">
                    {sourceArchive && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-accent-code/10 text-accent-code border border-accent-code/20 font-semibold text-[10px]">
                        <FolderArchive size={11} className="shrink-0" />
                        <span className="truncate max-w-[200px]">{sourceArchive}</span>
                      </span>
                    )}
                    {citedFiles.length > 0 && (
                      <span className="text-text-faint text-[10px] hidden sm:inline">
                        ({citedFiles.join(', ')})
                      </span>
                    )}
                    <span className="text-text-muted">
                      {msg.contexts?.length || 0} evidence contexts
                    </span>
                    {msg.trace && (
                      <>
                        <span>·</span>
                        <span className="flex items-center gap-1">
                          <Clock size={11} />
                          {(msg.trace?.total_ms ?? 0).toFixed(0)} ms
                        </span>
                      </>
                    )}
                  </div>

                  {msg.trace && (
                    <button
                      type="button"
                      onClick={() => onOpenTrace?.(msg)}
                      className="flex items-center gap-1 text-accent-code hover:underline cursor-pointer"
                    >
                      <Layers size={11} />
                      <span>Inspect Funnel</span>
                    </button>
                  )}
                </div>

                {/* Answer stream body */}
                <AnswerStream
                  content={msg.content}
                  isStreaming={msg.streaming}
                  insufficientEvidence={msg.insufficient_evidence}
                  citations={msg.citations}
                  contexts={msg.contexts}
                  onSelectCitation={onSelectCitation}
                  activeCitationTag={activeCitationTag}
                />

                {/* Latency & Faithfulness Metrics Pill (§5) */}
                {!msg.streaming && (
                  <MetricsPill
                    trace={msg.trace}
                    ttftMs={msg.metadata?.ttft_ms}
                    tokensPerSec={msg.metadata?.tokens_per_sec}
                    totalTokens={msg.metadata?.total_tokens}
                    faithfulness={msg.metadata?.faithfulness}
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
