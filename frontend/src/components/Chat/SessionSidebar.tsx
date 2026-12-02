import React, { useState } from 'react';
import { ChatSession } from '../../types';
import {
  Plus,
  Search,
  Pin,
  Trash2,
  Edit2,
  Check,
  X,
  MessageSquare,
  Download,
  FileText,
  Code,
} from 'lucide-react';
import { Button } from '../ui/Button';

interface SessionSidebarProps {
  sessions: ChatSession[];
  activeSessionId?: string;
  onSelectSession: (id: string) => void;
  onCreateSession: () => void;
  onRenameSession: (id: string, newTitle: string) => void;
  onPinSession: (id: string, pinned: boolean) => void;
  onDeleteSession: (id: string) => void;
  onExportSession: (id: string, format: 'markdown' | 'latex' | 'json') => void;
}

export const SessionSidebar: React.FC<SessionSidebarProps> = ({
  sessions,
  activeSessionId,
  onSelectSession,
  onCreateSession,
  onRenameSession,
  onPinSession,
  onDeleteSession,
  onExportSession,
}) => {
  const [search, setSearch] = useState('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [exportMenuId, setExportMenuId] = useState<string | null>(null);

  const filteredSessions = sessions.filter((s) =>
    s.title.toLowerCase().includes(search.toLowerCase())
  );

  const handleStartRename = (s: ChatSession, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(s.id);
    setEditTitle(s.title);
  };

  const handleSaveRename = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (editTitle.trim()) {
      onRenameSession(id, editTitle.trim());
    }
    setEditingId(null);
  };

  const handleCancelRename = (e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(null);
  };

  return (
    <div className="flex flex-col h-full bg-surface border-r border-border w-72 shrink-0 select-none font-sans text-xs">
      {/* Header & New Chat Button */}
      <div className="p-3 border-b border-border space-y-2">
        <Button
          onClick={onCreateSession}
          className="w-full flex items-center justify-center gap-2 py-2 text-xs font-semibold"
        >
          <Plus size={14} />
          <span>New Research Chat</span>
        </Button>

        {/* Search Input */}
        <div className="relative">
          <Search size={13} className="absolute left-2.5 top-2.5 text-text-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search sessions..."
            className="w-full pl-8 pr-2.5 py-1.5 rounded bg-raised border border-border text-text-main placeholder-text-muted text-xs focus:outline-none focus:ring-1 focus:ring-accent-code"
          />
        </div>
      </div>

      {/* Sessions List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {filteredSessions.length === 0 ? (
          <div className="py-8 text-center text-text-muted font-mono text-[11px]">
            No chat sessions found.
          </div>
        ) : (
          filteredSessions.map((s) => {
            const isActive = s.id === activeSessionId;
            const isEditing = s.id === editingId;

            return (
              <div
                key={s.id}
                onClick={() => onSelectSession(s.id)}
                className={`group relative flex items-center justify-between p-2 rounded-lg cursor-pointer transition-all border ${
                  isActive
                    ? 'bg-raised border-border-strong text-text-main font-semibold shadow-sm'
                    : 'border-transparent hover:bg-raised/60 text-text-muted hover:text-text-main'
                }`}
              >
                <div className="flex items-center gap-2 truncate flex-1 mr-1">
                  <MessageSquare
                    size={14}
                    className={`shrink-0 ${isActive ? 'text-accent-code' : 'text-text-faint'}`}
                  />

                  {isEditing ? (
                    <div className="flex items-center gap-1 flex-1" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="w-full px-1.5 py-0.5 rounded bg-surface border border-accent-code text-text-main text-xs focus:outline-none"
                        autoFocus
                      />
                      <button
                        onClick={(e) => handleSaveRename(s.id, e)}
                        className="p-1 hover:text-success"
                        title="Save"
                      >
                        <Check size={12} />
                      </button>
                      <button
                        onClick={handleCancelRename}
                        className="p-1 hover:text-warn"
                        title="Cancel"
                      >
                        <X size={12} />
                      </button>
                    </div>
                  ) : (
                    <div className="truncate text-xs">
                      <div className="truncate flex items-center gap-1">
                        {s.pinned && <Pin size={10} className="text-accent-code shrink-0 fill-current" />}
                        <span className="truncate">{s.title}</span>
                      </div>
                      <div className="text-[10px] text-text-faint font-mono mt-0.5">
                        {s.message_count} messages
                      </div>
                    </div>
                  )}
                </div>

                {/* Session Action Buttons */}
                {!isEditing && (
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onPinSession(s.id, !s.pinned);
                      }}
                      className={`p-1 rounded hover:bg-surface text-text-muted hover:text-text-main ${
                        s.pinned ? 'text-accent-code' : ''
                      }`}
                      title={s.pinned ? 'Unpin' : 'Pin session'}
                    >
                      <Pin size={12} />
                    </button>

                    <button
                      type="button"
                      onClick={(e) => handleStartRename(s, e)}
                      className="p-1 rounded hover:bg-surface text-text-muted hover:text-text-main"
                      title="Rename"
                    >
                      <Edit2 size={12} />
                    </button>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setExportMenuId(exportMenuId === s.id ? null : s.id);
                      }}
                      className="p-1 rounded hover:bg-surface text-text-muted hover:text-text-main"
                      title="Export"
                    >
                      <Download size={12} />
                    </button>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteSession(s.id);
                      }}
                      className="p-1 rounded hover:bg-surface text-text-muted hover:text-warn"
                      title="Delete"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                )}

                {/* Export Dropdown Menu */}
                {exportMenuId === s.id && (
                  <div
                    className="absolute right-2 top-8 z-50 bg-surface border border-border-strong rounded-md shadow-xl p-1 w-32 space-y-0.5"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      onClick={() => {
                        onExportSession(s.id, 'markdown');
                        setExportMenuId(null);
                      }}
                      className="w-full text-left px-2 py-1 rounded hover:bg-raised flex items-center gap-1.5 text-[11px]"
                    >
                      <FileText size={12} />
                      <span>Markdown</span>
                    </button>
                    <button
                      onClick={() => {
                        onExportSession(s.id, 'latex');
                        setExportMenuId(null);
                      }}
                      className="w-full text-left px-2 py-1 rounded hover:bg-raised flex items-center gap-1.5 text-[11px]"
                    >
                      <Code size={12} />
                      <span>LaTeX (.tex)</span>
                    </button>
                    <button
                      onClick={() => {
                        onExportSession(s.id, 'json');
                        setExportMenuId(null);
                      }}
                      className="w-full text-left px-2 py-1 rounded hover:bg-raised flex items-center gap-1.5 text-[11px]"
                    >
                      <Download size={12} />
                      <span>JSON Data</span>
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
