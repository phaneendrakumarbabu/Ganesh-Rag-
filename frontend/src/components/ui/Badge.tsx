import React from 'react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'code' | 'paper' | 'dense' | 'bm25' | 'rerank' | 'rrf' | 'neutral' | 'success' | 'warn' | 'danger';
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = 'neutral',
  children,
  ...props
}) => {
  const base = "inline-flex items-center px-1.5 py-0.5 rounded text-xs font-mono font-medium tracking-tight tabular-nums";

  const variants = {
    code: "bg-accent-code/10 text-accent-code border border-accent-code/20",
    paper: "bg-accent-paper/10 text-accent-paper border border-accent-paper/20",
    dense: "bg-dense/10 text-dense border border-dense/20",
    bm25: "bg-bm25/10 text-bm25 border border-bm25/20",
    rerank: "bg-rerank/10 text-rerank border border-rerank/20",
    rrf: "bg-surface text-text-muted border border-border-strong",
    neutral: "bg-raised text-text-muted border border-border",
    success: "bg-success/10 text-success border border-success/20",
    warn: "bg-warn/10 text-warn border border-warn/20",
    danger: "bg-danger/10 text-danger border border-danger/20",
  };

  return (
    <span className={twMerge(clsx(base, variants[variant], className))} {...props}>
      {children}
    </span>
  );
};
