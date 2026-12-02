import React, { useState, useEffect, useRef } from 'react';
import {
  Cpu,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Zap,
  HardDrive,
  Copy,
  Check,
  ArrowRight,
  Download,
  Trash2,
  Sliders,
  AlertTriangle,
  X,
  FileCode,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  fetchOllamaModels,
  switchOllamaModel,
  deleteOllamaModel,
  fetchContextConfig,
  updateContextConfig,
  streamModelPull,
  fetchTemplates,
  duplicateTemplate,
  deleteTemplate,
} from '../../services/api';
import {
  OllamaModelInfo,
  OllamaStatusResponse,
  ModelPullProgress,
  PromptTemplate,
} from '../../types';

interface ModelManagerProps {
  onModelSwitched?: (modelName: string) => void;
}

export const ModelManager: React.FC<ModelManagerProps> = ({ onModelSwitched }) => {
  const [data, setData] = useState<OllamaStatusResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [switchingModel, setSwitchingModel] = useState<string | null>(null);
  const [deletingModel, setDeletingModel] = useState<string | null>(null);
  const [notification, setNotification] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  // Pull State
  const [pullInput, setPullInput] = useState<string>('');
  const [isPulling, setIsPulling] = useState<boolean>(false);
  const [pullProgress, setPullProgress] = useState<ModelPullProgress | null>(null);
  const [pullSpeed, setPullSpeed] = useState<number>(0);
  const [pullEta, setPullEta] = useState<number | null>(null);
  const pullAbortController = useRef<AbortController | null>(null);
  const lastProgressRef = useRef<{ completed: number; time: number } | null>(null);

  // Context Window State
  const [numCtx, setNumCtx] = useState<number>(4096);
  const [isSavingCtx, setIsSavingCtx] = useState<boolean>(false);

  // Prompt Templates State
  const [templates, setTemplates] = useState<PromptTemplate[]>([]);
  const [selectedTemplate, setSelectedTemplate] = useState<PromptTemplate | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [modelsRes, ctxRes, tmplRes] = await Promise.all([
        fetchOllamaModels(),
        fetchContextConfig().catch(() => ({ current_num_ctx: 4096 })),
        fetchTemplates().catch(() => []),
      ]);
      setData(modelsRes);
      if (ctxRes?.current_num_ctx) {
        setNumCtx(ctxRes.current_num_ctx);
      }
      setTemplates(tmplRes);
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Could not connect to Ollama service.',
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSwitch = async (modelName: string) => {
    if (!modelName.trim()) return;
    setSwitchingModel(modelName);
    setNotification(null);

    try {
      const res = await switchOllamaModel(modelName.trim());
      setNotification({
        type: 'success',
        message: `Successfully switched active model to "${res.active_model}". Next RAG query will immediately use this model!`,
      });
      if (data) {
        setData({
          ...data,
          active_model: res.active_model,
        });
      }
      onModelSwitched?.(res.active_model);
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || `Failed to switch to model "${modelName}".`,
      });
    } finally {
      setSwitchingModel(null);
    }
  };

  const handleDelete = async (modelName: string) => {
    if (!confirm(`Are you sure you want to delete model '${modelName}' from local disk?`)) {
      return;
    }
    setDeletingModel(modelName);
    try {
      await deleteOllamaModel(modelName);
      setNotification({
        type: 'success',
        message: `Model '${modelName}' deleted successfully.`,
      });
      await loadData();
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || `Failed to delete model '${modelName}'.`,
      });
    } finally {
      setDeletingModel(null);
    }
  };

  const handleStartPull = async (tagToPull: string) => {
    const targetTag = tagToPull.trim();
    if (!targetTag) return;

    // Validate tag regex
    const valid = /^[a-zA-Z0-9_.-]+(:[a-zA-Z0-9_.-]+)?$/.test(targetTag);
    if (!valid) {
      setNotification({
        type: 'error',
        message: `Invalid model tag '${targetTag}'. Format must be 'name' or 'name:tag' (e.g. qwen2.5-coder:7b).`,
      });
      return;
    }

    setIsPulling(true);
    setPullProgress({ status: 'Initiating download...' });
    setNotification(null);
    lastProgressRef.current = null;
    pullAbortController.current = new AbortController();

    try {
      await streamModelPull(
        targetTag,
        {
          onProgress: (p) => {
            setPullProgress(p);
            if (p.completed && p.total) {
              const now = Date.now();
              if (lastProgressRef.current) {
                const elapsedSec = (now - lastProgressRef.current.time) / 1000;
                if (elapsedSec > 0.4) {
                  const bytesDiff = p.completed - lastProgressRef.current.completed;
                  const speedBytesPerSec = bytesDiff / elapsedSec;
                  const speedMbps = (speedBytesPerSec / (1024 * 1024));
                  setPullSpeed(Number(speedMbps.toFixed(2)));

                  const remainingBytes = p.total - p.completed;
                  if (speedBytesPerSec > 0) {
                    setPullEta(Math.round(remainingBytes / speedBytesPerSec));
                  }
                  lastProgressRef.current = { completed: p.completed, time: now };
                }
              } else {
                lastProgressRef.current = { completed: p.completed, time: now };
              }
            }
          },
          onDone: (res) => {
            setIsPulling(false);
            setPullProgress(null);
            setNotification({
              type: 'success',
              message: `Model '${res.model}' pulled successfully and ready for inference!`,
            });
            loadData();
          },
          onError: (err) => {
            setIsPulling(false);
            setPullProgress(null);
            setNotification({
              type: 'error',
              message: err.message || 'Failed to pull model.',
            });
          },
        },
        pullAbortController.current.signal
      );
    } catch (err: any) {
      setIsPulling(false);
      setPullProgress(null);
      setNotification({
        type: 'error',
        message: err.message || 'Failed to connect to pull service.',
      });
    }
  };

  const handleCancelPull = () => {
    if (pullAbortController.current) {
      pullAbortController.current.abort();
      setIsPulling(false);
      setPullProgress(null);
      setNotification({
        type: 'error',
        message: 'Model pull canceled.',
      });
    }
  };

  const handleSaveContext = async (newVal: number) => {
    setNumCtx(newVal);
    setIsSavingCtx(true);
    try {
      const activeModel = data?.active_model || 'llama3.2';
      await updateContextConfig(activeModel, newVal);
      setNotification({
        type: 'success',
        message: `Context window for '${activeModel}' set to ${newVal} tokens.`,
      });
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Failed to save context window configuration.',
      });
    } finally {
      setIsSavingCtx(false);
    }
  };

  const handleDuplicateTemplate = async (templateId: string) => {
    try {
      const copy = await duplicateTemplate(templateId);
      setNotification({
        type: 'success',
        message: `Duplicated template as '${copy.name}'.`,
      });
      const updated = await fetchTemplates();
      setTemplates(updated);
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Failed to duplicate template.',
      });
    }
  };

  const handleDeleteTemplate = async (templateId: string) => {
    try {
      await deleteTemplate(templateId);
      setNotification({
        type: 'success',
        message: 'Custom template removed.',
      });
      const updated = await fetchTemplates();
      setTemplates(updated);
    } catch (err: any) {
      setNotification({
        type: 'error',
        message: err.message || 'Failed to delete template.',
      });
    }
  };

  const formatBytes = (bytes?: number) => {
    if (!bytes) return 'Unknown size';
    const gb = bytes / (1024 * 1024 * 1024);
    if (gb >= 1) return `${gb.toFixed(2)} GB`;
    const mb = bytes / (1024 * 1024);
    return `${mb.toFixed(1)} MB`;
  };

  const suggestedTags = [
    { tag: 'qwen2.5-coder:7b', desc: 'Code reasoning AST expert' },
    { tag: 'deepseek-r1:8b', desc: 'Chain-of-thought reasoning' },
    { tag: 'llama3.2', desc: 'Fast 3.2B generalist' },
    { tag: 'mistral:latest', desc: 'Balanced 7B instruction' },
  ];

  const percentCompleted =
    pullProgress?.completed && pullProgress?.total
      ? Math.min(100, Math.round((pullProgress.completed / pullProgress.total) * 100))
      : null;

  return (
    <div className="max-w-5xl mx-auto space-y-6 font-mono text-xs">
      {/* Top Banner / Status Overview */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-border pb-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-accent-code/15 border border-accent-code/30 flex items-center justify-center text-accent-code">
              <Cpu size={22} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-text-main">Ollama Engine & Model Hub</h2>
                {data?.is_online ? (
                  <span className="flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-success/15 border border-success/30 text-success text-[10px] font-semibold">
                    <span className="w-2 h-2 rounded-full bg-success animate-pulse" />
                    Online & Ready
                  </span>
                ) : (
                  <span className="flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-dense/15 border border-dense/30 text-dense text-[10px] font-semibold">
                    <span className="w-2 h-2 rounded-full bg-dense" />
                    Daemon Offline
                  </span>
                )}
              </div>
              <p className="text-[11px] text-text-muted mt-0.5">
                Runtime model orchestration, in-app model pulling, context window tuning, and prompt template management.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
            <Button
              variant="secondary"
              onClick={loadData}
              disabled={loading || isPulling}
              className="flex items-center gap-1.5"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              <span>Refresh Models</span>
            </Button>
          </div>
        </div>

        {/* Server & Active Specs */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="p-3 bg-raised rounded-lg border border-border space-y-1">
            <div className="flex items-center gap-1.5 text-text-faint text-[10px] uppercase font-bold">
              <Zap size={12} className="text-accent-code" />
              <span>Active Inference LLM</span>
            </div>
            <div className="text-sm font-bold text-accent-code truncate">
              {data?.active_model || 'Loading...'}
            </div>
            <div className="text-[10px] text-text-muted">Serving /api/query answers</div>
          </div>

          <div className="p-3 bg-raised rounded-lg border border-border space-y-1">
            <div className="flex items-center gap-1.5 text-text-faint text-[10px] uppercase font-bold">
              <Sliders size={12} className="text-dense" />
              <span>Context Window (num_ctx)</span>
            </div>
            <div className="text-sm font-bold text-text-main truncate">
              {numCtx} tokens
            </div>
            <div className="text-[10px] text-text-muted">~{Math.round(numCtx * 4 / 1000)}k characters allocated</div>
          </div>

          <div className="p-3 bg-raised rounded-lg border border-border space-y-1">
            <div className="flex items-center gap-1.5 text-text-faint text-[10px] uppercase font-bold">
              <HardDrive size={12} className="text-accent-paper" />
              <span>Installed Models</span>
            </div>
            <div className="text-sm font-bold text-text-main">
              {data?.models ? `${data.models.length} model${data.models.length === 1 ? '' : 's'}` : '0 models'}
            </div>
            <div className="text-[10px] text-text-muted">Loaded on local hardware</div>
          </div>
        </div>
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

      {/* SECTION 1: IN-APP MODEL PULLING */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Download size={16} className="text-accent-code" />
              <h3 className="text-sm font-bold text-text-main">In-App Model Puller (Download from Ollama Library)</h3>
            </div>
            <p className="text-[11px] text-text-muted mt-0.5">
              Enter any model tag from the Ollama library to stream download directly into your local engine.
            </p>
          </div>
        </div>

        {/* Suggested Chips */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-text-faint text-[10px] uppercase font-semibold">Quick Suggestions:</span>
          {suggestedTags.map((chip) => (
            <button
              key={chip.tag}
              type="button"
              disabled={isPulling}
              onClick={() => {
                setPullInput(chip.tag);
                handleStartPull(chip.tag);
              }}
              className="px-2.5 py-1 rounded-md bg-raised hover:bg-raised/80 border border-border hover:border-accent-code text-text-main hover:text-accent-code text-[11px] flex items-center gap-1.5 transition-colors disabled:opacity-50"
            >
              <Download size={11} />
              <span>{chip.tag}</span>
              <span className="text-[9px] text-text-faint">({chip.desc})</span>
            </button>
          ))}
        </div>

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleStartPull(pullInput);
          }}
          className="flex flex-col sm:flex-row gap-2"
        >
          <input
            type="text"
            value={pullInput}
            onChange={(e) => setPullInput(e.target.value)}
            disabled={isPulling}
            placeholder="e.g. qwen2.5-coder:7b or deepseek-r1:8b"
            className="flex-1 px-3.5 py-2 rounded-lg bg-raised border border-border focus:border-accent-code text-text-main placeholder-text-faint focus:outline-none text-xs disabled:opacity-60"
          />
          {isPulling ? (
            <Button
              type="button"
              variant="ghost"
              onClick={handleCancelPull}
              className="flex items-center justify-center gap-1.5 text-destructive border border-destructive/40 hover:bg-destructive/15"
            >
              <X size={13} />
              <span>Cancel Download</span>
            </Button>
          ) : (
            <Button
              type="submit"
              variant="primary"
              disabled={!pullInput.trim()}
              className="flex items-center justify-center gap-1.5"
            >
              <Download size={13} />
              <span>Pull Model</span>
            </Button>
          )}
        </form>

        {/* Live Progress Bar */}
        {isPulling && (
          <div className="p-4 bg-raised rounded-lg border border-accent-code/40 space-y-2.5 animate-fadeIn">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-text-main flex items-center gap-2">
                <RefreshCw size={13} className="animate-spin text-accent-code" />
                <span>{pullProgress?.status || 'Downloading model layers...'}</span>
              </span>
              <span className="text-accent-code font-bold">
                {percentCompleted !== null ? `${percentCompleted}%` : 'Streaming...'}
              </span>
            </div>

            {/* Progress Track */}
            <div className="w-full h-2 bg-bg rounded-full overflow-hidden border border-border">
              <div
                className="h-full bg-accent-code transition-all duration-300"
                style={{ width: `${percentCompleted || 10}%` }}
              />
            </div>

            {/* Details (Speed, ETA, Bytes) */}
            <div className="flex items-center justify-between text-[11px] text-text-muted">
              <div>
                {pullProgress?.completed && pullProgress?.total && (
                  <span>
                    {formatBytes(pullProgress.completed)} / {formatBytes(pullProgress.total)}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3">
                {pullSpeed > 0 && <span>Speed: <strong>{pullSpeed} MB/s</strong></span>}
                {pullEta !== null && <span>ETA: <strong>{pullEta}s</strong></span>}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* SECTION 2: CONTEXT WINDOW CONTROL (num_ctx) */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Sliders size={16} className="text-dense" />
              <h3 className="text-sm font-bold text-text-main">Context Window Allocation (num_ctx)</h3>
            </div>
            <p className="text-[11px] text-text-muted mt-0.5">
              Control the maximum token context passed to Ollama. Higher values retain more code and paper sections.
            </p>
          </div>
          <span className="text-xs font-bold text-dense px-2.5 py-1 bg-dense/10 border border-dense/30 rounded-md">
            {numCtx} tokens
          </span>
        </div>

        {/* Truncation Warning */}
        {numCtx < 3500 && (
          <div className="p-3 bg-dense/10 border border-dense/30 rounded-lg flex items-center gap-2 text-dense text-[11px]">
            <AlertTriangle size={15} className="shrink-0" />
            <span>
              Warning: Technical RAG prompts typically require 3,500+ tokens. A {numCtx} token window may truncate retrieved AST chunks.
            </span>
          </div>
        )}

        {/* Segmented Preset Buttons */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {[2048, 4096, 8192, 16384, 32768].map((size) => (
            <button
              key={size}
              type="button"
              onClick={() => handleSaveContext(size)}
              disabled={isSavingCtx}
              className={`p-2 rounded-lg border text-center font-mono text-xs transition-all ${
                numCtx === size
                  ? 'bg-accent-code text-bg font-bold border-accent-code shadow-xs'
                  : 'bg-raised hover:bg-raised/80 text-text-muted hover:text-text-main border-border'
              }`}
            >
              <div>{size}</div>
              <div className="text-[9px] opacity-75">
                {size === 2048 ? 'Default' : size === 8192 ? 'Recommended' : size === 32768 ? 'Max Deep' : `${size / 1024}k`}
              </div>
            </button>
          ))}
        </div>

        {/* Slider */}
        <div className="space-y-1.5 pt-2">
          <input
            type="range"
            min="2048"
            max="32768"
            step="1024"
            value={numCtx}
            onChange={(e) => setNumCtx(Number(e.target.value))}
            onMouseUp={() => handleSaveContext(numCtx)}
            className="w-full accent-accent-code cursor-pointer"
          />
          <div className="flex justify-between text-[10px] text-text-faint">
            <span>2,048 (Low VRAM)</span>
            <span>8,192 (Balanced)</span>
            <span>16,384 (Multi-File)</span>
            <span>32,768 (Heavy Context)</span>
          </div>
        </div>
      </div>

      {/* SECTION 3: INSTALLED MODELS LIST */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-text-main">Installed Models on Local Machine</h3>
            <p className="text-[11px] text-text-muted">
              Select any of the models installed in your local Ollama daemon to activate it instantly.
            </p>
          </div>
        </div>

        {data?.models && data.models.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.models.map((m: OllamaModelInfo) => {
              const isActive =
                data.active_model === m.name ||
                data.active_model === m.model ||
                data.active_model.startsWith(m.name) ||
                m.name.startsWith(data.active_model);

              const isThisSwitching = switchingModel === m.name;
              const isThisDeleting = deletingModel === m.name;

              return (
                <div
                  key={m.name}
                  className={`p-4 rounded-lg border transition-all space-y-3 ${
                    isActive
                      ? 'bg-accent-code/10 border-accent-code/50 shadow-xs'
                      : 'bg-raised/60 border-border hover:border-border-strong'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1 overflow-hidden">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-text-main truncate">{m.name}</span>
                        {isActive && (
                          <span className="px-2 py-0.5 rounded bg-accent-code text-bg font-bold text-[10px] tracking-wide shrink-0">
                            ACTIVE
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 text-[10px] text-text-muted">
                        {m.parameter_size && (
                          <span className="px-1.5 py-0.5 rounded bg-bg border border-border text-accent-paper">
                            {m.parameter_size}
                          </span>
                        )}
                        {m.family && (
                          <span className="px-1.5 py-0.5 rounded bg-bg border border-border text-dense">
                            {m.family}
                          </span>
                        )}
                        {m.quantization && (
                          <span className="px-1.5 py-0.5 rounded bg-bg border border-border text-text-faint">
                            {m.quantization}
                          </span>
                        )}
                        <span className="px-1.5 py-0.5 rounded bg-bg border border-border text-text-muted">
                          {formatBytes(m.size)}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      {isActive ? (
                        <div className="flex items-center gap-1 text-success text-xs font-semibold px-2 py-1 bg-success/15 rounded border border-success/30">
                          <Check size={14} />
                          <span>In Use</span>
                        </div>
                      ) : (
                        <Button
                          variant="secondary"
                          onClick={() => handleSwitch(m.name)}
                          disabled={switchingModel !== null || isThisDeleting}
                          className="flex items-center gap-1 text-xs"
                        >
                          {isThisSwitching ? (
                            <RefreshCw size={12} className="animate-spin" />
                          ) : (
                            <ArrowRight size={12} />
                          )}
                          <span>Activate</span>
                        </Button>
                      )}

                      {!isActive && (
                        <button
                          type="button"
                          onClick={() => handleDelete(m.name)}
                          disabled={isThisDeleting || isThisSwitching}
                          className="p-1.5 rounded hover:bg-destructive/20 text-text-muted hover:text-destructive transition-colors"
                          title={`Delete ${m.name} from disk`}
                        >
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  </div>

                  {m.modified_at && (
                    <div className="text-[10px] text-text-faint pt-1 border-t border-border/40">
                      Modified: {new Date(m.modified_at).toLocaleDateString()}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="p-8 bg-raised rounded-lg text-center space-y-2 text-text-muted">
            <AlertCircle size={24} className="mx-auto text-dense" />
            <p className="font-semibold text-text-main">No Ollama models detected</p>
            <p className="text-[11px]">
              Use the In-App Model Puller above or run `ollama serve` in terminal.
            </p>
          </div>
        )}
      </div>

      {/* SECTION 4: PROMPT TEMPLATES MANAGER */}
      <div className="p-6 bg-surface border border-border rounded-xl shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <FileCode size={16} className="text-accent-paper" />
              <h3 className="text-sm font-bold text-text-main">Server-Side Versioned Prompt Templates</h3>
            </div>
            <p className="text-[11px] text-text-muted mt-0.5">
              Select, duplicate, or inspect prompt templates for code architecture, paper reviews, and concise QA.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {templates.map((tmpl) => (
            <div
              key={tmpl.id}
              className="p-3.5 bg-raised rounded-lg border border-border space-y-2 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-bold text-text-main text-xs">{tmpl.name}</span>
                  <Badge variant={tmpl.is_preset ? 'code' : 'paper'}>
                    v{tmpl.version} {tmpl.is_preset ? 'Preset' : 'Custom'}
                  </Badge>
                </div>
                <p className="text-[11px] text-text-muted mt-1 leading-relaxed">
                  {tmpl.description}
                </p>
              </div>

              <div className="pt-2 flex items-center justify-between gap-2 border-t border-border/50">
                <Button
                  variant="secondary"
                  onClick={() => setSelectedTemplate(tmpl)}
                  className="text-[10px] py-1 px-2"
                >
                  Inspect Prompt
                </Button>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => handleDuplicateTemplate(tmpl.id)}
                    className="p-1.5 rounded hover:bg-surface border border-border text-text-muted hover:text-text-main"
                    title="Duplicate template"
                  >
                    <Copy size={12} />
                  </button>
                  {!tmpl.is_preset && (
                    <button
                      type="button"
                      onClick={() => handleDeleteTemplate(tmpl.id)}
                      className="p-1.5 rounded hover:bg-destructive/20 border border-border text-text-muted hover:text-destructive"
                      title="Delete custom template"
                    >
                      <Trash2 size={12} />
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Template Inspect Modal */}
        {selectedTemplate && (
          <div className="p-4 bg-raised/80 border border-accent-code/50 rounded-lg space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-bold text-text-main">{selectedTemplate.name} (v{selectedTemplate.version})</span>
              <button
                type="button"
                onClick={() => setSelectedTemplate(null)}
                className="text-text-muted hover:text-text-main text-xs"
              >
                ✕
              </button>
            </div>
            <pre className="p-3 bg-bg rounded border border-border text-[11px] whitespace-pre-wrap leading-relaxed text-text-main">
              {selectedTemplate.system_prompt}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
};
