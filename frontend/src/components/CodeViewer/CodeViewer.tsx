import React, { useState } from 'react';
import { Copy, Check, FileCode } from 'lucide-react';

interface CodeViewerProps {
  filepath: string;
  content: string;
  startLine?: number;
  endLine?: number;
  highlightStart?: number;
  highlightEnd?: number;
  symbolName?: string;
}

export const CodeViewer: React.FC<CodeViewerProps> = ({
  filepath,
  content,
  startLine = 1,
  highlightStart,
  highlightEnd,
  symbolName,
}) => {
  const [copied, setCopied] = useState(false);

  const lines = content.split('\n');

  const handleCopyPath = () => {
    navigator.clipboard.writeText(filepath);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="flex flex-col h-full border border-border rounded-lg bg-surface overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 bg-raised border-b border-border text-xs font-mono">
        <div className="flex items-center gap-2 truncate">
          <FileCode size={14} className="text-accent-code shrink-0" />
          <span className="text-text-main font-semibold truncate">{filepath}</span>
          {symbolName && (
            <span className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-muted text-[11px]">
              {symbolName}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={handleCopyPath}
          className="flex items-center gap-1 px-2 py-1 rounded hover:bg-surface border border-transparent hover:border-border text-text-muted hover:text-text-main transition-colors"
          title="Copy file path"
        >
          {copied ? <Check size={12} className="text-success" /> : <Copy size={12} />}
          <span className="text-[11px]">{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>

      {/* Code Area */}
      <div className="flex-1 overflow-auto p-2 font-mono text-xs leading-relaxed">
        <table className="w-full border-collapse">
          <tbody>
            {lines.map((line, idx) => {
              const currentLineNumber = startLine + idx;
              const isHighlighted =
                highlightStart !== undefined &&
                highlightEnd !== undefined &&
                currentLineNumber >= highlightStart &&
                currentLineNumber <= highlightEnd;

              return (
                <tr
                  key={idx}
                  className={`group transition-colors ${
                    isHighlighted
                      ? 'bg-accent-code/15'
                      : 'hover:bg-raised/60'
                  }`}
                >
                  {/* Gutter / Line Number */}
                  <td className="w-12 select-none pr-3 text-right text-text-faint group-hover:text-text-muted align-top border-r border-border/40 relative">
                    {isHighlighted && (
                      <span className="absolute left-0 top-0 bottom-0 w-1 bg-accent-code" />
                    )}
                    {currentLineNumber}
                  </td>
                  {/* Line Content */}
                  <td className="pl-3 pr-2 whitespace-pre font-mono text-text-main align-top">
                    {line || ' '}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
