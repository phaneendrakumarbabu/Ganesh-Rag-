import React, { useState, useEffect } from 'react';
import {
  Swords,
  Zap,
  Clock,
  Gauge,
  BookmarkCheck,
  ThumbsUp,
  Award,
  RefreshCw,
  Send,
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  Layers,
  ChevronRight,
  TrendingUp,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  fetchOllamaModels,
  runArenaQuery,
  recordArenaVote,
  fetchArenaVotes,
} from '../../services/api';
import {
  OllamaModelInfo,
  ArenaQueryResponse,
  ArenaStatsResponse,
} from '../../types';

export const ArenaMode: React.FC = () => {
  const [models, setModels] = useState<OllamaModelInfo[]>([]);
  const [modelA, setModelA] = useState<string>('llama3.2');
  const [modelB, setModelB] = useState<string>('llama3.2');
  const [query, setQuery] = useState<string>('');
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [arenaResponse, setArenaResponse] = useState<ArenaQueryResponse | null>(null);
  const [notification, setNotification] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [votedWinner, setVotedWinner] = useState<string | null>(null);
  const [comment, setComment] = useState<string>('');
  const [stats, setStats] = useState<ArenaStatsResponse | null>(null);
  const [showStats, setShowStats] = useState<boolean>(false);
  const [showContexts, setShowContexts] = useState<boolean>(false);

  useEffect(() => {
    fetchOllamaModels()
      .then((res) => {
        setModels(res.models);
        if (res.models.length > 0) {
          setModelA(res.models[0].name);
          setModelB(res.models.length > 1 ? res.models[1].name : res.models[0].name);
        }
      })
      .catch(() => {});

    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const s = await fetchArenaVotes();
      setStats(s);
    } catch {
      // Ignore
    }
  };

  const handleRun = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim() || isRunning) return;

    setIsRunning(true);
    setArenaResponse(null);
    setVotedWinner(null);
    setNotification(null);

    try {
      const res = await runArenaQuery({
        query: query.trim(),
        model_a: modelA,
        model_b: modelB,
      });
      setArenaResponse(res);
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Arena evaluation failed.',
      });
    } finally {
      setIsRunning(false);
    }
  };

  const handleVote = async (winner: 'model_a' | 'model_b' | 'tie') => {
    if (!arenaResponse) return;
    try {
      await recordArenaVote({
        query: arenaResponse.query,
        model_a: arenaResponse.result_a.model,
        model_b: arenaResponse.result_b.model,
        winner,
        comment: comment.trim() || undefined,
      });
      setVotedWinner(winner);
      setNotification({
        type: 'success',
        message: `Vote recorded for ${winner === 'model_a' ? modelA : winner === 'model_b' ? modelB : 'Tie'}!`,
      });
      loadStats();
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Failed to submit vote.',
      });
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6 font-mono text-xs">
      {/* Top Header Card */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-border pb-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-accent-code/15 border border-accent-code/30 flex items-center justify-center text-accent-code">
              <Swords size={22} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-text-main">LLM Arena Mode</h2>
                <span className="px-2 py-0.5 rounded-full bg-accent-code/15 border border-accent-code/30 text-accent-code text-[10px] font-semibold">
                  Concurrent Evaluation
                </span>
              </div>
              <p className="text-[11px] text-text-muted mt-0.5">
                Run identical queries through shared retrieved AST/Paper context into two models concurrently. Compare TTFT, token speed, and citation fidelity.
              </p>
            </div>
          </div>

          <Button
            variant="secondary"
            onClick={() => setShowStats(!showStats)}
            className="flex items-center gap-1.5"
          >
            <TrendingUp size={13} />
            <span>{showStats ? 'Hide Leaderboard' : 'View Arena Leaderboard'}</span>
          </Button>
        </div>

        {/* Model Selectors & Query Input */}
        <form onSubmit={handleRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {/* Model A Selector */}
            <div className="p-3 bg-raised rounded-lg border border-border space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-accent-code flex items-center gap-1.5">
                  <Award size={13} /> Model A (Left Pane)
                </span>
                <Badge variant="code">Competitor 1</Badge>
              </div>
              <select
                value={modelA}
                onChange={(e) => setModelA(e.target.value)}
                disabled={isRunning}
                className="w-full bg-surface border border-border rounded px-3 py-2 text-text-main focus:outline-none focus:border-accent-code text-xs"
              >
                {models.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name} {m.parameter_size ? `(${m.parameter_size})` : ''}
                  </option>
                ))}
              </select>
            </div>

            {/* Model B Selector */}
            <div className="p-3 bg-raised rounded-lg border border-border space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-dense flex items-center gap-1.5">
                  <Award size={13} /> Model B (Right Pane)
                </span>
                <Badge variant="paper">Competitor 2</Badge>
              </div>
              <select
                value={modelB}
                onChange={(e) => setModelB(e.target.value)}
                disabled={isRunning}
                className="w-full bg-surface border border-border rounded px-3 py-2 text-text-main focus:outline-none focus:border-dense text-xs"
              >
                {models.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name} {m.parameter_size ? `(${m.parameter_size})` : ''}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Query Bar */}
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              disabled={isRunning}
              placeholder="Ask any technical or research question to benchmark both models (e.g. 'How is token validation implemented in auth service?')..."
              className="flex-1 px-4 py-2.5 rounded-lg bg-raised border border-border focus:border-accent-code text-text-main placeholder-text-faint focus:outline-none text-xs"
            />
            <Button
              type="submit"
              variant="primary"
              disabled={!query.trim() || isRunning}
              className="flex items-center justify-center gap-1.5 px-6"
            >
              {isRunning ? <RefreshCw size={13} className="animate-spin" /> : <Send size={13} />}
              <span>{isRunning ? 'Benchmarking...' : 'Run Arena'}</span>
            </Button>
          </div>
        </form>
      </div>

      {/* Notifications */}
      {notification && (
        <div
          className={`p-4 rounded-lg border flex items-start gap-3 transition-all ${
            notification.type === 'success'
              ? 'bg-success/10 border-success/30 text-success'
              : 'bg-destructive/10 border-destructive/30 text-destructive'
          }`}
        >
          {notification.type === 'success' ? (
            <CheckCircle2 size={18} className="shrink-0 mt-0.5" />
          ) : (
            <AlertCircle size={18} className="shrink-0 mt-0.5" />
          )}
          <div className="flex-1">
            <p className="font-semibold">{notification.message}</p>
          </div>
          <button
            onClick={() => setNotification(null)}
            className="text-text-muted hover:text-text-main text-xs font-bold px-1"
          >
            ✕
          </button>
        </div>
      )}

      {/* Leaderboard Drawer */}
      {showStats && stats && (
        <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <h3 className="text-sm font-bold text-text-main flex items-center gap-2">
              <TrendingUp size={16} className="text-accent-code" />
              <span>Arena Community Win Rates ({stats.total_votes} Total Votes)</span>
            </h3>
            <button
              onClick={() => setShowStats(false)}
              className="text-text-muted hover:text-text-main text-xs"
            >
              ✕
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {Object.entries(stats.model_stats).map(([mName, s]) => {
              const winRate = s.total > 0 ? Math.round((s.wins / s.total) * 100) : 0;
              return (
                <div key={mName} className="p-3.5 bg-raised rounded-lg border border-border space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-text-main truncate text-xs">{mName}</span>
                    <span className="text-success font-bold">{winRate}% Wins</span>
                  </div>
                  <div className="w-full bg-bg h-2 rounded-full overflow-hidden border border-border">
                    <div className="bg-success h-full" style={{ width: `${winRate}%` }} />
                  </div>
                  <div className="flex justify-between text-[10px] text-text-muted">
                    <span>{s.wins} Wins</span>
                    <span>{s.losses} Losses</span>
                    <span>{s.ties} Ties</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Arena Results Split View */}
      {arenaResponse && (
        <div className="space-y-4">
          {/* Shared Context Info */}
          <div className="p-3 bg-surface border border-border rounded-lg flex items-center justify-between">
            <button
              type="button"
              onClick={() => setShowContexts(!showContexts)}
              className="flex items-center gap-2 text-text-muted hover:text-text-main font-semibold"
            >
              <Layers size={14} className="text-accent-code" />
              <span>Shared Retrieved Context ({arenaResponse.contexts.length} chunks used identically for both)</span>
              {showContexts ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            </button>
            <Badge variant="code">Single Retrieval Pass</Badge>
          </div>

          {showContexts && (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2 p-3 bg-raised rounded-lg border border-border">
              {arenaResponse.contexts.map((ctx, i) => (
                <div key={i} className="p-2.5 bg-bg rounded border border-border space-y-1 text-[11px]">
                  <span className="font-bold text-accent-code truncate block">
                    {ctx.filepath || ctx.filename || `Chunk ${i + 1}`}
                  </span>
                  <p className="text-text-muted line-clamp-3 leading-relaxed">
                    {ctx.content}
                  </p>
                </div>
              ))}
            </div>
          )}

          {/* Side-by-Side Results */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Model A Card */}
            <div className="p-5 bg-surface border border-border rounded-xl space-y-4 flex flex-col justify-between shadow-xs">
              <div className="space-y-3">
                <div className="flex items-center justify-between border-b border-border pb-3">
                  <div className="flex items-center gap-2">
                    <div className="w-6 h-6 rounded bg-accent-code/20 text-accent-code flex items-center justify-center font-bold">
                      A
                    </div>
                    <span className="font-bold text-text-main text-sm">{arenaResponse.result_a.model}</span>
                  </div>
                  <Badge variant="code">Model A</Badge>
                </div>

                {/* Metrics Pill Grid */}
                <div className="grid grid-cols-4 gap-2 text-[10px] text-center">
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Clock size={10} /> TTFT</div>
                    <div className="font-bold text-accent-code text-xs mt-0.5">{arenaResponse.result_a.ttft_ms}ms</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Gauge size={10} /> Speed</div>
                    <div className="font-bold text-success text-xs mt-0.5">{arenaResponse.result_a.tokens_per_sec} t/s</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Zap size={10} /> Total</div>
                    <div className="font-bold text-text-main text-xs mt-0.5">{arenaResponse.result_a.total_ms}ms</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><BookmarkCheck size={10} /> Citations</div>
                    <div className="font-bold text-accent-paper text-xs mt-0.5">{arenaResponse.result_a.citations_count}</div>
                  </div>
                </div>

                {/* Answer Content */}
                <div className="p-4 bg-raised/50 rounded-lg border border-border text-xs leading-relaxed text-text-main whitespace-pre-wrap max-h-96 overflow-y-auto">
                  {arenaResponse.result_a.answer}
                </div>
              </div>

              {/* Vote for A Button */}
              <Button
                variant={votedWinner === 'model_a' ? 'primary' : 'secondary'}
                onClick={() => handleVote('model_a')}
                disabled={votedWinner !== null}
                className="w-full flex items-center justify-center gap-2 mt-2"
              >
                <ThumbsUp size={13} />
                <span>{votedWinner === 'model_a' ? '✓ You Voted for Model A' : 'Vote Model A Winner'}</span>
              </Button>
            </div>

            {/* Model B Card */}
            <div className="p-5 bg-surface border border-border rounded-xl space-y-4 flex flex-col justify-between shadow-xs">
              <div className="space-y-3">
                <div className="flex items-center justify-between border-b border-border pb-3">
                  <div className="flex items-center gap-2">
                    <div className="w-6 h-6 rounded bg-dense/20 text-dense flex items-center justify-center font-bold">
                      B
                    </div>
                    <span className="font-bold text-text-main text-sm">{arenaResponse.result_b.model}</span>
                  </div>
                  <Badge variant="paper">Model B</Badge>
                </div>

                {/* Metrics Pill Grid */}
                <div className="grid grid-cols-4 gap-2 text-[10px] text-center">
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Clock size={10} /> TTFT</div>
                    <div className="font-bold text-dense text-xs mt-0.5">{arenaResponse.result_b.ttft_ms}ms</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Gauge size={10} /> Speed</div>
                    <div className="font-bold text-success text-xs mt-0.5">{arenaResponse.result_b.tokens_per_sec} t/s</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><Zap size={10} /> Total</div>
                    <div className="font-bold text-text-main text-xs mt-0.5">{arenaResponse.result_b.total_ms}ms</div>
                  </div>
                  <div className="p-2 bg-raised rounded border border-border">
                    <div className="text-text-faint flex items-center justify-center gap-1"><BookmarkCheck size={10} /> Citations</div>
                    <div className="font-bold text-accent-paper text-xs mt-0.5">{arenaResponse.result_b.citations_count}</div>
                  </div>
                </div>

                {/* Answer Content */}
                <div className="p-4 bg-raised/50 rounded-lg border border-border text-xs leading-relaxed text-text-main whitespace-pre-wrap max-h-96 overflow-y-auto">
                  {arenaResponse.result_b.answer}
                </div>
              </div>

              {/* Vote for B Button */}
              <Button
                variant={votedWinner === 'model_b' ? 'primary' : 'secondary'}
                onClick={() => handleVote('model_b')}
                disabled={votedWinner !== null}
                className="w-full flex items-center justify-center gap-2 mt-2"
              >
                <ThumbsUp size={13} />
                <span>{votedWinner === 'model_b' ? '✓ You Voted for Model B' : 'Vote Model B Winner'}</span>
              </Button>
            </div>
          </div>

          {/* Optional Vote Feedback Input */}
          <div className="max-w-md mx-auto pt-2">
            <input
              type="text"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Optional feedback: why did you prefer this model? (e.g. cleaner code, exact citations)"
              className="w-full px-3 py-1.5 rounded-lg bg-surface border border-border text-text-main text-[11px] focus:outline-none focus:border-accent-code"
            />
          </div>

          {/* Vote Tie Option */}
          <div className="flex items-center justify-center gap-3 pt-1">
            <Button
              variant={votedWinner === 'tie' ? 'primary' : 'ghost'}
              onClick={() => handleVote('tie')}
              disabled={votedWinner !== null}
              className="text-text-muted hover:text-text-main text-xs"
            >
              {votedWinner === 'tie' ? '✓ You Voted Tie' : 'It is a Tie (Both performed equally)'}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
