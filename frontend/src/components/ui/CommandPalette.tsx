import React, { useState, useEffect } from 'react';
import { NavItem, KnowledgeMode, ThemeMode } from '../../types';
import {
  Search,
  LayoutDashboard,
  FolderGit2,
  BookOpen,
  MessageSquare,
  BarChart3,
  Sun,
  Moon,
  FileCode,
  FileText,
  Cpu,
  Swords,
} from 'lucide-react';

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectNav: (item: NavItem) => void;
  onToggleMode: () => void;
  onToggleTheme: () => void;
  currentMode: KnowledgeMode;
  currentTheme: ThemeMode;
}

interface CommandItem {
  id: string;
  label: string;
  category: string;
  icon: React.ReactNode;
  shortcut?: string;
  action: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  isOpen,
  onClose,
  onSelectNav,
  onToggleMode,
  onToggleTheme,
  currentMode,
  currentTheme,
}) => {
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);

  // Global ⌘K / Ctrl+K listener and shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        if (isOpen) onClose();
      } else if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  const commands: CommandItem[] = [
    {
      id: 'nav-dashboard',
      label: 'Go to Dashboard',
      category: 'Navigation',
      icon: <LayoutDashboard size={14} />,
      shortcut: 'G D',
      action: () => {
        onSelectNav('dashboard');
        onClose();
      },
    },
    {
      id: 'nav-chat',
      label: 'Go to Grounded Chat',
      category: 'Navigation',
      icon: <MessageSquare size={14} />,
      shortcut: 'G C',
      action: () => {
        onSelectNav('chat');
        onClose();
      },
    },
    {
      id: 'nav-models',
      label: 'Go to Ollama Models (Switch LLM)',
      category: 'Navigation',
      icon: <Cpu size={14} />,
      shortcut: 'G M',
      action: () => {
        onSelectNav('models');
        onClose();
      },
    },
    {
      id: 'nav-arena',
      label: 'Go to LLM Arena Mode (Compare Models)',
      category: 'Navigation',
      icon: <Swords size={14} />,
      shortcut: 'G A',
      action: () => {
        onSelectNav('arena');
        onClose();
      },
    },
    {
      id: 'nav-search',
      label: 'Go to Fast Search',
      category: 'Navigation',
      icon: <Search size={14} />,
      shortcut: 'G S',
      action: () => {
        onSelectNav('search');
        onClose();
      },
    },
    {
      id: 'nav-repos',
      label: 'Go to Repositories & Ingest',
      category: 'Navigation',
      icon: <FolderGit2 size={14} />,
      shortcut: 'G R',
      action: () => {
        onSelectNav('repositories');
        onClose();
      },
    },
    {
      id: 'nav-papers',
      label: 'Go to Research Papers & QA',
      category: 'Navigation',
      icon: <BookOpen size={14} />,
      shortcut: 'G P',
      action: () => {
        onSelectNav('papers');
        onClose();
      },
    },
    {
      id: 'nav-eval',
      label: 'Go to Evaluation & Ablation',
      category: 'Navigation',
      icon: <BarChart3 size={14} />,
      shortcut: 'G E',
      action: () => {
        onSelectNav('evaluation');
        onClose();
      },
    },
    {
      id: 'toggle-mode',
      label: `Switch to ${currentMode === 'code' ? 'Research Paper' : 'Technical Code'} Mode`,
      category: 'Modes',
      icon: currentMode === 'code' ? <FileText size={14} /> : <FileCode size={14} />,
      action: () => {
        onToggleMode();
        onClose();
      },
    },
    {
      id: 'toggle-theme',
      label: `Switch to ${currentTheme === 'dark' ? 'Light' : 'Dark'} Theme`,
      category: 'Appearance',
      icon: currentTheme === 'dark' ? <Sun size={14} /> : <Moon size={14} />,
      action: () => {
        onToggleTheme();
        onClose();
      },
    },
  ];

  const filteredCommands = commands.filter((c) =>
    c.label.toLowerCase().includes(query.toLowerCase()) ||
    c.category.toLowerCase().includes(query.toLowerCase())
  );

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex((prev) => (prev < filteredCommands.length - 1 ? prev + 1 : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((prev) => (prev > 0 ? prev - 1 : filteredCommands.length - 1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (filteredCommands[selectedIndex]) {
        filteredCommands[selectedIndex].action();
      }
    }
  };

  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Command Palette"
      className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/60 backdrop-blur-xs p-4 animate-in fade-in duration-100"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg bg-surface border border-border-strong rounded-xl shadow-2xl overflow-hidden font-mono text-xs flex flex-col"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleKeyDown}
      >
        {/* Search Input Bar */}
        <div className="flex items-center gap-2.5 px-3 py-2.5 border-b border-border bg-raised/40">
          <Search size={15} className="text-text-muted shrink-0" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a command or jump to screen..."
            className="flex-1 bg-transparent text-text-main placeholder:text-text-faint focus:outline-none"
            aria-label="Command input"
          />
          <kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-[10px] text-text-faint">
            ESC
          </kbd>
        </div>

        {/* Command list */}
        <div className="max-h-72 overflow-auto p-1.5 divide-y divide-border/20">
          {filteredCommands.length === 0 ? (
            <div className="p-4 text-center text-text-muted">No commands found.</div>
          ) : (
            filteredCommands.map((cmd, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={cmd.id}
                  onClick={cmd.action}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`flex items-center justify-between px-3 py-2 rounded-lg cursor-pointer transition-colors ${isSelected ? 'bg-accent-code/15 text-text-main font-semibold' : 'text-text-muted'
                    }`}
                >
                  <div className="flex items-center gap-2.5">
                    <span className="text-accent-code">{cmd.icon}</span>
                    <span>{cmd.label}</span>
                  </div>
                  {cmd.shortcut && (
                    <kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-[10px] text-text-faint">
                      {cmd.shortcut}
                    </kbd>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
