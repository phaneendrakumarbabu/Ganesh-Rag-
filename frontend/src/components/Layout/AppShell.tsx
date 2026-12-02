import React, { useState, useEffect } from 'react';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { KnowledgeMode, ThemeMode, DensityMode, NavItem } from '../../types';

interface AppShellProps {
  children?: React.ReactNode;
  currentTab: NavItem;
  onSelectTab: (tab: NavItem) => void;
  mode?: KnowledgeMode;
  onToggleMode?: () => void;
  theme?: ThemeMode;
  onToggleTheme?: () => void;
  onOpenCommandPalette?: () => void;
}

export const AppShell: React.FC<AppShellProps> = ({
  children,
  currentTab,
  onSelectTab,
  mode = 'code',
  onToggleMode,
  theme = 'dark',
  onToggleTheme,
  onOpenCommandPalette,
}) => {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [density, setDensity] = useState<DensityMode>('comfortable');
  const [activeCollection] = useState('demo-engineering-corpus');

  // Handle dark/light theme switching with DOM sync
  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
      root.classList.remove('light');
    } else {
      root.classList.remove('dark');
      root.classList.add('light');
    }
  }, [theme]);

  // Global Keyboard Shortcuts
  useEffect(() => {
    let pendingG = false;
    let gTimeout: number;

    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't intercept when typing in inputs/textareas
      const target = e.target as HTMLElement;
      if (['INPUT', 'TEXTAREA'].includes(target.tagName) || target.isContentEditable) {
        return;
      }

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        onOpenCommandPalette?.();
        return;
      }

      if (e.key === 'g' && !pendingG) {
        pendingG = true;
        gTimeout = window.setTimeout(() => {
          pendingG = false;
        }, 1000);
        return;
      }

      if (pendingG) {
        pendingG = false;
        clearTimeout(gTimeout);
        if (e.key === 'd') onSelectTab('dashboard');
        else if (e.key === 'c') onSelectTab('chat');
        else if (e.key === 's') onSelectTab('search');
        else if (e.key === 'e') onSelectTab('evaluation');
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      clearTimeout(gTimeout);
    };
  }, [onSelectTab, onOpenCommandPalette]);

  const toggleDensity = () => {
    setDensity((prev) => (prev === 'comfortable' ? 'compact' : 'comfortable'));
  };

  return (
    <div className={`h-screen w-screen overflow-hidden flex bg-bg text-text-main ${density === 'compact' ? 'text-xs' : 'text-sm'}`}>
      <Sidebar
        currentTab={currentTab}
        onSelectTab={onSelectTab}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed(!sidebarCollapsed)}
      />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden h-full">
        <TopBar
          mode={mode}
          onToggleMode={() => onToggleMode?.()}
          theme={theme}
          onToggleTheme={() => onToggleTheme?.()}
          density={density}
          onToggleDensity={toggleDensity}
          activeCollection={activeCollection}
          onOpenCommandPalette={() => onOpenCommandPalette?.()}
        />
        <main className="flex-1 overflow-hidden relative flex flex-col bg-bg">
          {children}
        </main>
      </div>
    </div>
  );
};
