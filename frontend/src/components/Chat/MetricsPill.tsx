import React, { useState } from 'react';
import { Clock, Zap, Cpu, Layers, ShieldCheck, AlertTriangle, ShieldAlert } from 'lucide-react';
import { RetrievalTraceEvent } from '../../types';

interface FaithfulnessData {
  score: number;
  percentage: number;
  label: 'Grounded' | 'Partly grounded' | 'Potential speculation';
  total_claims: number;
  supported_claims: number;
  unsupported_sentences: string[];
}

interface MetricsPillProps {
  trace?: RetrievalTraceEvent;
  ttftMs?: number;
  tokensPerSec?: number;
  totalTokens?: number;
  faithfulness?: FaithfulnessData;
  onHighlightUnsupported?: (sentences: string[]) => void;
}

export const MetricsPill: React.FC<MetricsPillProps> = ({
  trace,
  ttftMs,
  tokensPerSec,
  totalTokens,
  faithfulness,
  onHighlightUnsupported,
}) => {
  const [showDetails, setShowDetails] = useState(false);

  const isNum = (v: any): v is number => typeof v === 'number' && !isNaN(v);
  const unsupported = Array.isArray(faithfulness?.unsupported_sentences) ? faithfulness.unsupported_sentences : [];

  const getFaithfulnessBadge = () => {
    if (!faithfulness) return null;
    const { percentage, label } = faithfulness;

    let colorClasses = 'bg-success/10 text-success border-success/30';
    let Icon = ShieldCheck;

    if (label === 'Partly grounded') {
      colorClasses = 'bg-amber-500/10 text-amber-500 border-amber-500/30';
      Icon = AlertTriangle;
    } else if (label === 'Potential speculation') {
      colorClasses = 'bg-warn/10 text-warn border-warn/30';
      Icon = ShieldAlert;
    }

    return (
      <button
        type="button"
        onClick={() => {
          setShowDetails(!showDetails);
          if (unsupported.length > 0) {
            onHighlightUnsupported?.(unsupported);
          }
        }}
        className={`flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-semibold transition-all hover:scale-105 ${colorClasses}`}
        title="Click to view claim-level NLI grounding verification"
      >
        <Icon size={11} />
        <span>{label} {percentage ?? 100}%</span>
      </button>
    );
  };

  return (
    <div className="mt-2.5 pt-2 border-t border-border/40 font-mono text-[10px] text-text-muted select-none">
      <div className="flex flex-wrap items-center gap-3">
        {/* Faithfulness Chip */}
        {getFaithfulnessBadge()}

        {/* TTFT */}
        {isNum(ttftMs) && (
          <div className="flex items-center gap-1" title="Time To First Token">
            <Zap size={11} className="text-accent-code" />
            <span>TTFT: <strong className="text-text-main">{ttftMs.toFixed(0)} ms</strong></span>
          </div>
        )}

        {/* Tokens / Sec */}
        {isNum(tokensPerSec) && tokensPerSec > 0 && (
          <div className="flex items-center gap-1" title="Generation Speed">
            <Cpu size={11} className="text-accent-code" />
            <span>Speed: <strong className="text-text-main">{tokensPerSec.toFixed(1)} tok/s</strong></span>
          </div>
        )}

        {/* Retrieval Latency */}
        {trace && (isNum(trace.dense_ms) || isNum(trace.bm25_ms)) && (
          <div className="flex items-center gap-1" title="Dense + BM25 concurrent retrieval latency">
            <Layers size={11} className="text-text-faint" />
            <span>Retr: <strong className="text-text-main">{((trace.dense_ms || 0) + (trace.bm25_ms || 0)).toFixed(1)} ms</strong></span>
          </div>
        )}

        {/* Rerank Latency */}
        {trace && isNum(trace.rerank_ms) && trace.rerank_ms > 0 && (
          <div className="flex items-center gap-1" title="Cross-Encoder Reranker latency">
            <span>Rerank: <strong className="text-text-main">{trace.rerank_ms.toFixed(1)} ms</strong></span>
          </div>
        )}

        {/* Total Latency */}
        {trace && isNum(trace.total_ms) && (
          <div className="flex items-center gap-1 ml-auto" title="Total response latency">
            <Clock size={11} className="text-text-faint" />
            <span>Total: <strong className="text-text-main">{trace.total_ms.toFixed(0)} ms</strong></span>
          </div>
        )}

        {/* Tokens Count */}
        {isNum(totalTokens) && totalTokens > 0 && (
          <div className="flex items-center gap-1" title="Generated response tokens">
            <span>Tokens: <strong className="text-text-main">{totalTokens}</strong></span>
          </div>
        )}

        {/* Context Tokens */}
        {trace && isNum(trace.tokens_after) && trace.tokens_after > 0 && (
          <div className="flex items-center gap-1" title="Prompt context tokens after compression">
            <span>Context: <strong className="text-text-main">{trace.tokens_after} tok</strong></span>
          </div>
        )}
      </div>

      {/* Faithfulness Details Drawer */}
      {showDetails && faithfulness && (
        <div className="mt-2 p-2.5 bg-raised/90 border border-border rounded-lg space-y-1.5 animate-fadeIn">
          <div className="flex items-center justify-between text-[11px] font-bold text-text-main">
            <span>Claim-Level NLI Verification</span>
            <span>{faithfulness.supported_claims ?? 0} / {faithfulness.total_claims ?? 0} claims verified</span>
          </div>
          {unsupported.length > 0 ? (
            <div className="space-y-1 pt-1">
              <div className="text-[10px] text-warn font-semibold">
                Potential speculation / ungrounded claims detected:
              </div>
              {unsupported.map((s, idx) => (
                <div key={idx} className="p-1.5 rounded bg-warn/10 border border-warn/20 text-text-main text-[10px] leading-relaxed">
                  "{s}"
                </div>
              ))}
            </div>
          ) : (
            <div className="text-[10px] text-success font-semibold pt-1">
              All factual claims are strictly grounded in cited source blocks.
            </div>
          )}
        </div>
      )}
    </div>
  );
};
