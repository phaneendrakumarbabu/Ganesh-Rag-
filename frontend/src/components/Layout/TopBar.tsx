import React from 'react';
import {
  Code,
  GraduationCap,
  Sun,
  Moon,
  Command,
  Database,
  Layers,
} from 'lucide-react';
import { KnowledgeMode, ThemeMode, DensityMode } from '../../types';
import { Badge } from '../ui/Badge';

interface TopBarProps {
  mode: KnowledgeMode;
  onToggleMode: (mode: KnowledgeMode) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  density: DensityMode;
  onToggleDensity: () => void;
  activeCollection: string;
  onOpenCommandPalette: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  mode,
  onToggleMode,
  theme,
  onToggleTheme,
  density,
  onToggleDensity,
  activeCollection,
  onOpenCommandPalette,
}) => {
  return (
    <header className="h-14 bg-surface border-b border-border flex items-center justify-between px-4 z-10">
      {/* Left: Collection Switcher & Breadcrumbs */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5 px-2.5 py-1 bg-raised rounded border border-border text-xs font-mono">
          <Database size={14} className="text-text-muted" />
          <span className="text-text-muted">Collection:</span>
          <span className="text-text-main font-semibold">{activeCollection}</span>
        </div>
      </div>

      {/* Center: Command Palette Trigger */}
      <button
        onClick={onOpenCommandPalette}
        className="hidden md:flex items-center gap-3 px-3 py-1.5 bg-raised hover:bg-overlay rounded-md border border-border text-xs text-text-muted hover:text-text-main transition-colors w-72 justify-between"
      >
        <span className="flex items-center gap-2">
          <Command size={14} />
          <span>Quick actions & jump...</span>
        </span>
        <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-bg border border-border-strong text-text-muted">
          ⌘K
        </kbd>
      </button>

      {/* Right Controls: Mode Toggle, Density, Theme, Health */}
      <div className="flex items-center gap-2">
        {/* Knowledge Mode Toggle */}
        <div className="flex items-center p-0.5 bg-bg rounded-md border border-border text-xs">
          <button
            onClick={() => onToggleMode('code')}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded transition-colors ${
              mode === 'code'
                ? 'bg-accent-code/15 text-accent-code font-medium border border-accent-code/30'
                : 'text-text-muted hover:text-text-main'
            }`}
          >
            <Code size={13} strokeWidth={1.75} />
            <span>Technical</span>
          </button>
          <button
            onClick={() => onToggleMode('paper')}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded transition-colors ${
              mode === 'paper'
                ? 'bg-accent-paper/15 text-accent-paper font-medium border border-accent-paper/30'
                : 'text-text-muted hover:text-text-main'
            }`}
          >
            <GraduationCap size={14} strokeWidth={1.75} />
            <span>Research</span>
          </button>
        </div>

        {/* Density Toggle */}
        <button
          onClick={onToggleDensity}
          className="p-1.5 rounded-md hover:bg-raised text-text-muted hover:text-text-main border border-transparent hover:border-border transition-colors text-xs font-mono"
          title={`Density: ${density}`}
          aria-label="Toggle density"
        >
          <Layers size={16} strokeWidth={1.5} />
        </button>

        {/* Theme Toggle */}
        <button
          onClick={onToggleTheme}
          className="p-1.5 rounded-md hover:bg-raised text-text-muted hover:text-text-main border border-transparent hover:border-border transition-colors"
          title={`Theme: ${theme}`}
          aria-label="Toggle theme"
        >
          {theme === 'dark' ? <Moon size={16} strokeWidth={1.5} /> : <Sun size={16} strokeWidth={1.5} />}
        </button>

        {/* Service Ready Indicator */}
        <Badge variant="success" className="gap-1 hidden sm:inline-flex">
          <span className="w-1.5 h-1.5 rounded-full bg-success"></span>
          <span>ONLINE</span>
        </Badge>
      </div>
    </header>
  );
};
