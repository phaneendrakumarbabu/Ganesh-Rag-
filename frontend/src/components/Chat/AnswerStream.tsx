import React, { useMemo } from 'react';
import { CitationTag, ChunkContext } from '../../types';
import { CitationChip } from '../Citation/CitationChip';
import { AlertCircle, Sparkles, ChevronDown } from 'lucide-react';
import { KatexRenderer } from '../ui/KatexRenderer';

interface AnswerStreamProps {
  content: string;
  isStreaming?: boolean;
  insufficientEvidence?: boolean;
  citations?: CitationTag[];
  contexts?: ChunkContext[];
  onSelectCitation?: (cit: CitationTag, ctx?: ChunkContext) => void;
  activeCitationTag?: string;
}

// Regex matching [Source: ...] citations
const CITATION_REGEX = /\[Source:\s*([^\]]+)\]/g;

function renderTextWithMath(rawText: string, keyPrefix: string): React.ReactNode[] {
  const mathRegex = /\$\$([\s\S]+?)\$\$|\$([^\$\n]+?)\$/g;
  const nodes: React.ReactNode[] = [];
  let cur = 0;
  let m: RegExpExecArray | null;

  while ((m = mathRegex.exec(rawText)) !== null) {
    if (m.index > cur) {
      nodes.push(<span key={`${keyPrefix}-t-${cur}`}>{rawText.slice(cur, m.index)}</span>);
    }
    const isBlock = Boolean(m[1]);
    const expr = isBlock ? m[1] : m[2];
    nodes.push(
      <KatexRenderer key={`${keyPrefix}-m-${m.index}`} math={expr.trim()} block={isBlock} />
    );
    cur = mathRegex.lastIndex;
  }

  if (cur < rawText.length) {
    nodes.push(<span key={`${keyPrefix}-t-${cur}`}>{rawText.slice(cur)}</span>);
  }
  return nodes;
}

export const AnswerStream: React.FC<AnswerStreamProps> = ({
  content,
  isStreaming = false,
  insufficientEvidence = false,
  citations = [],
  contexts = [],
  onSelectCitation,
  activeCitationTag,
}) => {
  // Map citations by their raw tag string or normalized key
  const citationMap = useMemo(() => {
    const map = new Map<string, CitationTag>();
    for (const c of citations) {
      map.set(c.tag.trim(), c);
      // Also match normalized variants
      const norm = c.tag.replace(/^\[Source:\s*/, '').replace(/\]$/, '').trim();
      map.set(norm, c);
    }
    return map;
  }, [citations]);

  // Map contexts by filename or paper_id
  const contextMap = useMemo(() => {
    const map = new Map<string, ChunkContext>();
    for (const ctx of contexts) {
      if (ctx.filepath) map.set(ctx.filepath, ctx);
      if (ctx.paper_id) map.set(ctx.paper_id, ctx);
      if (ctx.filename) map.set(ctx.filename, ctx);
    }
    return map;
  }, [contexts]);

  // Extract <think> reasoning blocks (e.g. from DeepSeek-R1 or Qwen)
  const { reasoning, mainContent } = useMemo(() => {
    if (!content) return { reasoning: '', mainContent: '' };
    const thinkStart = content.indexOf('<think>');
    if (thinkStart === -1) {
      return { reasoning: '', mainContent: content };
    }

    const thinkEnd = content.indexOf('</think>');
    if (thinkEnd === -1) {
      // Still streaming reasoning
      const r = content.slice(thinkStart + 7);
      return { reasoning: r, mainContent: '' };
    }

    const r = content.slice(thinkStart + 7, thinkEnd).trim();
    const rest = (content.slice(0, thinkStart) + content.slice(thinkEnd + 8)).trim();
    return { reasoning: r, mainContent: rest };
  }, [content]);

  // Parse text into tokens / citation blocks with KaTeX math rendering
  const renderedNodes = useMemo(() => {
    const textToRender = mainContent;
    if (!textToRender) return null;

    const parts: React.ReactNode[] = [];
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    // Reset regex index
    CITATION_REGEX.lastIndex = 0;

    while ((match = CITATION_REGEX.exec(textToRender)) !== null) {
      const matchStart = match.index;
      const matchEnd = CITATION_REGEX.lastIndex;

      // Text before citation (render with math support)
      if (matchStart > lastIndex) {
        const textSegment = textToRender.slice(lastIndex, matchStart);
        parts.push(...renderTextWithMath(textSegment, `seg-${lastIndex}`));
      }

      const fullTag = match[0];
      const inner = match[1].trim();

      const existingCitation = citationMap.get(fullTag) || citationMap.get(inner);

      // Create fallback citation tag if not yet in metadata
      const citationObj: CitationTag = existingCitation || {
        tag: fullTag,
        status: isStreaming ? 'pending' : 'verified',
        filepath: inner.includes('/') ? inner.split('#')[0] : undefined,
        paper_id: inner.endsWith('.pdf') || inner.includes('Page=') ? inner.split('#')[0] : undefined,
      };

      // Match context
      const key = citationObj.filepath || citationObj.paper_id || '';
      const matchedContext = contextMap.get(key);

      parts.push(
        <CitationChip
          key={`cit-${matchStart}`}
          citation={citationObj}
          context={matchedContext}
          onSelect={onSelectCitation}
          isActive={activeCitationTag === citationObj.tag}
        />
      );

      lastIndex = matchEnd;
    }

    // Trailing text (render with math support)
    if (lastIndex < textToRender.length) {
      const textSegment = textToRender.slice(lastIndex);
      parts.push(...renderTextWithMath(textSegment, `seg-${lastIndex}`));
    }

    return parts;
  }, [mainContent, citationMap, contextMap, onSelectCitation, activeCitationTag, isStreaming]);

  // Render insufficient evidence card if flagged (§8 refusal path)
  if (insufficientEvidence) {
    return (
      <div className="p-4 rounded-lg border border-border bg-raised/50 space-y-2 font-mono text-xs text-text-muted">
        <div className="flex items-center gap-2 text-text-main font-semibold">
          <AlertCircle size={15} className="text-warn" />
          <span>No Supporting Evidence Found</span>
        </div>
        <p className="leading-relaxed">
          The indexed technical codebase and research papers do not contain sufficient verified
          evidence to answer this query.
        </p>
      </div>
    );
  }

  return (
    <div
      aria-live="polite"
      className="text-xs font-sans text-text-main leading-relaxed space-y-2 whitespace-pre-wrap"
    >
      {/* Collapsible Reasoning Block */}
      {reasoning && (
        <details className="mb-3 p-2.5 rounded-lg border border-border bg-raised/70 text-text-muted font-mono text-[11px] group" open={!mainContent}>
          <summary className="cursor-pointer font-bold text-text-main flex items-center gap-1.5 hover:text-accent-code select-none">
            <Sparkles size={13} className="text-accent-code animate-pulse" />
            <span>Chain-of-Thought Reasoning ({reasoning.length} chars)</span>
            <ChevronDown size={12} className="ml-auto transition-transform group-open:rotate-180" />
          </summary>
          <div className="mt-2 pl-3 border-l-2 border-accent-code/40 whitespace-pre-wrap text-text-muted leading-relaxed max-h-60 overflow-y-auto font-mono text-[10px]">
            {reasoning}
          </div>
        </details>
      )}

      {renderedNodes}
      {isStreaming && (
        <span
          className="inline-block w-1.5 h-3.5 ml-1 bg-accent-code animate-pulse align-middle"
          aria-hidden="true"
        />
      )}
    </div>
  );
};
