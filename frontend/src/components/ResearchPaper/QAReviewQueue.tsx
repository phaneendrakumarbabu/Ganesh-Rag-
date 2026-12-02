import React, { useState, useEffect } from 'react';
import { QACandidateItem } from '../../types';
import { Check, X, ChevronLeft, ChevronRight, FileText, Sparkles } from 'lucide-react';
import { Button } from '../ui/Button';

interface QAReviewQueueProps {
  items: QACandidateItem[];
  onUpdateItemStatus?: (id: string, status: 'accepted' | 'edited' | 'rejected', editedAnswer?: string) => void;
  onCommitVerified?: () => void;
}

export const QAReviewQueue: React.FC<QAReviewQueueProps> = ({
  items,
  onUpdateItemStatus,
  onCommitVerified,
}) => {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isEditing, setIsEditing] = useState(false);
  const [editedGroundTruth, setEditedGroundTruth] = useState('');

  const currentItem = items[currentIndex];

  useEffect(() => {
    if (currentItem) {
      setEditedGroundTruth(currentItem.ground_truth);
      setIsEditing(false);
    }
  }, [currentIndex, currentItem]);

  // Keyboard navigation & actions: A (accept), E (edit), R (reject), J/K (prev/next)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Ignore if user is currently typing in input/textarea
      if (['INPUT', 'TEXTAREA'].includes((document.activeElement as HTMLElement)?.tagName)) {
        return;
      }

      if (e.key === 'a' || e.key === 'A') {
        handleAccept();
      } else if (e.key === 'r' || e.key === 'R') {
        handleReject();
      } else if (e.key === 'e' || e.key === 'E') {
        setIsEditing(true);
      } else if (e.key === 'j' || e.key === 'J') {
        if (currentIndex < items.length - 1) setCurrentIndex((i) => i + 1);
      } else if (e.key === 'k' || e.key === 'K') {
        if (currentIndex > 0) setCurrentIndex((i) => i - 1);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, items, currentItem]);

  const handleAccept = () => {
    if (!currentItem) return;
    onUpdateItemStatus?.(currentItem.id, 'accepted');
    if (currentIndex < items.length - 1) setCurrentIndex((i) => i + 1);
  };

  const handleReject = () => {
    if (!currentItem) return;
    onUpdateItemStatus?.(currentItem.id, 'rejected');
    if (currentIndex < items.length - 1) setCurrentIndex((i) => i + 1);
  };

  const handleSaveEdit = () => {
    if (!currentItem) return;
    onUpdateItemStatus?.(currentItem.id, 'edited', editedGroundTruth);
    setIsEditing(false);
    if (currentIndex < items.length - 1) setCurrentIndex((i) => i + 1);
  };

  if (!currentItem) {
    return (
      <div className="p-8 text-center bg-surface border border-border rounded-lg space-y-3 font-mono text-xs text-text-muted">
        <Sparkles size={20} className="mx-auto text-accent-code" />
        <p>No QA candidates remaining in the review queue.</p>
        <Button variant="secondary" onClick={onCommitVerified}>
          Export Verified Dataset to JSONL (§10a)
        </Button>
      </div>
    );
  }

  const verifiedCount = items.filter((it) => it.status === 'accepted' || it.status === 'edited').length;

  return (
    <div className="border border-border rounded-lg bg-surface p-5 space-y-5">
      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div>
          <h3 className="text-sm font-semibold font-mono text-text-main">
            Human-in-the-Loop QA Review Queue (§10a)
          </h3>
          <p className="text-xs text-text-muted">
            Ground-truth dataset validation. LLM candidate output is never ground truth without review.
          </p>
        </div>

        <div className="flex items-center gap-3 font-mono text-xs">
          <span className="text-text-muted">
            Progress: <strong className="text-text-main">{currentIndex + 1}</strong> / {items.length}
          </span>
          <span className="text-success text-[11px]">
            ({verifiedCount} verified)
          </span>
          <Button variant="primary" onClick={onCommitVerified}>
            Commit Verified ({verifiedCount})
          </Button>
        </div>
      </div>

      {/* Shortcuts pill */}
      <div className="flex items-center gap-4 text-[11px] font-mono text-text-faint bg-raised px-3 py-1.5 rounded border border-border">
        <span>Shortcuts:</span>
        <span><kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-main">A</kbd> Accept</span>
        <span><kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-main">E</kbd> Edit</span>
        <span><kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-main">R</kbd> Reject</span>
        <span><kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-main">J / K</kbd> Next / Prev</span>
      </div>

      {/* Side-by-side Review Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Left: Question & Candidate Answer */}
        <div className="border border-border bg-raised/30 rounded-lg p-4 space-y-4">
          <div className="space-y-1">
            <span className="text-[11px] font-mono text-text-faint uppercase tracking-wider">
              Candidate Question
            </span>
            <div className="text-xs font-semibold text-text-main font-sans">
              {currentItem.question}
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono text-text-faint uppercase tracking-wider">
                Ground Truth Answer
              </span>
              <button
                type="button"
                onClick={() => setIsEditing(!isEditing)}
                className="text-[11px] font-mono text-accent-code hover:underline"
              >
                {isEditing ? 'Cancel Edit' : 'Edit Answer (E)'}
              </button>
            </div>

            {isEditing ? (
              <div className="space-y-2">
                <textarea
                  value={editedGroundTruth}
                  onChange={(e) => setEditedGroundTruth(e.target.value)}
                  rows={4}
                  className="w-full bg-surface border border-border rounded p-2 text-xs font-sans text-text-main focus:outline-none focus:ring-1 focus:ring-accent-code"
                />
                <Button variant="primary" onClick={handleSaveEdit}>
                  Save & Accept
                </Button>
              </div>
            ) : (
              <p className="text-xs text-text-main leading-relaxed bg-surface p-3 rounded border border-border">
                {currentItem.ground_truth}
              </p>
            )}
          </div>
        </div>

        {/* Right: Source Document Passage */}
        <div className="border border-border bg-surface rounded-lg p-4 space-y-2">
          <div className="flex items-center justify-between text-[11px] font-mono text-text-faint border-b border-border pb-1.5">
            <div className="flex items-center gap-1.5 truncate max-w-[80%]">
              <FileText size={13} className="text-accent-paper" />
              <span className="truncate">{currentItem.source_paper || currentItem.filepath}</span>
            </div>
            {currentItem.page !== undefined && <span>Page {currentItem.page}</span>}
          </div>

          <div className="pt-2">
            <span className="text-[10px] font-mono text-accent-paper uppercase tracking-wider block mb-1">
              Grounded Evidence Passage
            </span>
            <p className="font-serif text-xs leading-relaxed text-text-main bg-accent-paper/5 p-3 rounded border border-accent-paper/20">
              {currentItem.expected_sources.join(', ') || 'Source passage referenced by QA candidate.'}
            </p>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex items-center justify-between pt-2">
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
            disabled={currentIndex === 0}
          >
            <ChevronLeft size={14} className="mr-1" /> Previous (K)
          </Button>
          <Button
            variant="ghost"
            onClick={() => setCurrentIndex((i) => Math.min(items.length - 1, i + 1))}
            disabled={currentIndex === items.length - 1}
          >
            Next (J) <ChevronRight size={14} className="ml-1" />
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleReject}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-danger/10 border border-danger/30 text-danger hover:bg-danger/20 text-xs font-mono transition-colors"
          >
            <X size={13} />
            <span>Reject (R)</span>
          </button>
          <button
            type="button"
            onClick={handleAccept}
            className="flex items-center gap-1.5 px-4 py-1.5 rounded bg-success text-surface font-semibold hover:opacity-90 text-xs font-mono transition-opacity"
          >
            <Check size={13} className="stroke-[2.5]" />
            <span>Accept (A)</span>
          </button>
        </div>
      </div>
    </div>
  );
};
