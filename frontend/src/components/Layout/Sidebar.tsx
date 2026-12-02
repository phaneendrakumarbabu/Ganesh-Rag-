import React from 'react';
import {
  LayoutDashboard,
  FolderGit2,
  FileText,
  BookOpen,
  MessageSquare,
  Search,
  FlaskConical,
  Settings,
  Cpu,
  Swords,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  LucideIcon,
} from 'lucide-react';
import { NavItem } from '../../types';

interface SidebarProps {
  currentTab: NavItem;
  onSelectTab: (tab: NavItem) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  collapsed,
  onToggleCollapse,
}) => {
  const navItems: { id: NavItem; label: string; icon: LucideIcon; shortcut?: string }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, shortcut: 'g d' },
    { id: 'repositories', label: 'Repositories', icon: FolderGit2 },
    { id: 'papers', label: 'Research Papers', icon: FileText },
    { id: 'documentation', label: 'Documentation', icon: BookOpen },
    { id: 'chat', label: 'Chat', icon: MessageSquare, shortcut: 'g c' },
    { id: 'models', label: 'Ollama Models', icon: Cpu, shortcut: 'g m' },
    { id: 'arena', label: 'LLM Arena', icon: Swords, shortcut: 'g a' },
    { id: 'search', label: 'Search', icon: Search, shortcut: 'g s' },
    { id: 'evaluation', label: 'Evaluation', icon: FlaskConical, shortcut: 'g e' },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside
      className={`h-screen bg-surface border-r border-border flex flex-col transition-all duration-200 select-none z-20 ${
        collapsed ? 'w-16' : 'w-60'
      }`}
      aria-label="Main Navigation"
    >
      {/* Brand Header */}
      <div className="h-14 border-b border-border flex items-center justify-between px-3.5">
        {!collapsed && (
          <div className="flex items-center gap-2 overflow-hidden">
            <div className="w-7 h-7 rounded bg-accent-code/15 border border-accent-code/30 flex items-center justify-center text-accent-code">
              <ShieldCheck size={16} strokeWidth={1.5} />
            </div>
            <div className="flex flex-col">
              <span className="font-mono text-xs font-semibold tracking-tight text-text-main truncate">
                RAG PROVENANCE
              </span>
              <span className="font-mono text-[10px] text-text-faint truncate">
                v1.0.0 · AST-HYBRID
              </span>
            </div>
          </div>
        )}
        {collapsed && (
          <div className="w-full flex justify-center">
            <div className="w-8 h-8 rounded bg-accent-code/15 border border-accent-code/30 flex items-center justify-center text-accent-code">
              <ShieldCheck size={18} strokeWidth={1.5} />
            </div>
          </div>
        )}
        <button
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="p-1 rounded text-text-muted hover:text-text-main hover:bg-raised transition-colors focus-visible:outline-none"
        >
          {collapsed ? <ChevronRight size={16} strokeWidth={1.5} /> : <ChevronLeft size={16} strokeWidth={1.5} />}
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 py-3 px-2 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelectTab(item.id)}
              className={`w-full flex items-center gap-3 px-2.5 py-2 rounded-md text-sm font-medium transition-colors duration-150 ${
                isActive
                  ? 'bg-raised text-text-main border border-border-strong'
                  : 'text-text-muted hover:text-text-main hover:bg-raised/60 border border-transparent'
              }`}
              title={collapsed ? `${item.label} (${item.shortcut || ''})` : undefined}
            >
              <Icon size={18} strokeWidth={1.5} className={isActive ? 'text-accent-code' : 'text-text-muted'} />
              {!collapsed && (
                <div className="flex-1 flex items-center justify-between overflow-hidden">
                  <span className="truncate">{item.label}</span>
                  {item.shortcut && (
                    <kbd className="font-mono text-[10px] px-1 py-0.5 rounded bg-bg text-text-faint border border-border">
                      {item.shortcut}
                    </kbd>
                  )}
                </div>
              )}
            </button>
          );
        })}
      </nav>

      {/* System Status Footprint */}
      <div className="p-3 border-t border-border">
        {!collapsed ? (
          <div className="bg-raised rounded p-2 text-xs font-mono space-y-1">
            <div className="flex items-center justify-between text-text-muted">
              <span>HNSW Vector</span>
              <span className="text-success">ready</span>
            </div>
            <div className="flex items-center justify-between text-text-muted">
              <span>BM25 In-Mem</span>
              <span className="text-success">active</span>
            </div>
          </div>
        ) : (
          <div className="flex justify-center" title="Qdrant & BM25 Active">
            <div className="w-2.5 h-2.5 rounded-full bg-success animate-pulse" />
          </div>
        )}
      </div>
    </aside>
  );
};
