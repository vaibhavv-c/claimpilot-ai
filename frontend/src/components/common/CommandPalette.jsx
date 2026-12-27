import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell,
  ClipboardList,
  FilePlus2,
  FolderOpen,
  LayoutDashboard,
  Moon,
  Package,
  Plus,
  Search,
  Settings,
  Sun,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';

export function CommandPalette({ open, onClose }) {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const { resolved, toggleTheme } = useTheme();
  const [query, setQuery] = useState('');
  const [activeIdx, setActiveIdx] = useState(0);
  const inputRef = useRef(null);
  const lastFocusRef = useRef(null);

  const actions = useMemo(() => {
    const base = isAuthenticated
      ? [
          { id: 'dash', label: 'Overview', group: 'Navigate', icon: LayoutDashboard, run: () => navigate('/dashboard') },
          { id: 'products', label: 'My Products', group: 'Navigate', icon: Package, run: () => navigate('/products') },
          { id: 'claims', label: 'My Claims', group: 'Navigate', icon: ClipboardList, run: () => navigate('/claims') },
          { id: 'docs', label: 'Documents', group: 'Navigate', icon: FolderOpen, run: () => navigate('/vault') },
          { id: 'rem', label: 'Reminders', group: 'Navigate', icon: Bell, run: () => navigate('/reminders') },
          { id: 'settings', label: 'Settings', group: 'Navigate', icon: Settings, run: () => navigate('/settings') },
          { id: 'new-claim', label: 'New Claim', group: 'Actions', icon: FilePlus2, run: () => navigate('/claims/new') },
          { id: 'add-prod', label: 'Add Product', group: 'Actions', icon: Plus, run: () => navigate('/products/new') },
        ]
      : [
          { id: 'home', label: 'Home', group: 'Navigate', icon: LayoutDashboard, run: () => navigate('/') },
          { id: 'guest', label: 'Guest Demo', group: 'Navigate', icon: FilePlus2, run: () => navigate('/guest') },
          { id: 'how', label: 'How It Works', group: 'Navigate', icon: ClipboardList, run: () => navigate('/how-it-works') },
          { id: 'login', label: 'Sign in', group: 'Actions', icon: Settings, run: () => navigate('/login') },
        ];
    base.push({
      id: 'theme',
      label: `Switch to ${resolved === 'dark' ? 'Light' : 'Dark'} Mode`,
      group: 'Preferences',
      icon: resolved === 'dark' ? Sun : Moon,
      run: () => toggleTheme(),
    });
    return base;
  }, [isAuthenticated, navigate, resolved, toggleTheme]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter((a) => a.label.toLowerCase().includes(q) || a.group.toLowerCase().includes(q));
  }, [actions, query]);

  useEffect(() => {
    if (open) {
      lastFocusRef.current = document.activeElement;
      setQuery('');
      setActiveIdx(0);
      window.setTimeout(() => inputRef.current?.focus(), 20);
    } else if (lastFocusRef.current && typeof lastFocusRef.current.focus === 'function') {
      lastFocusRef.current.focus();
      lastFocusRef.current = null;
    }
  }, [open]);

  if (!open) return null;

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      onClose();
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIdx((i) => Math.min(filtered.length - 1, i + 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIdx((i) => Math.max(0, i - 1));
    } else if (e.key === 'Enter' && filtered[activeIdx]) {
      e.preventDefault();
      filtered[activeIdx].run();
      onClose();
    }
  };

  return (
    <div className="cmdk-backdrop" onClick={onClose} role="dialog" aria-modal="true" aria-label="Quick command palette">
      <div className="cmdk-panel" onClick={(e) => e.stopPropagation()} onKeyDown={handleKeyDown}>
        <div className="cmdk-input-row">
          <Search size={17} color="var(--text-muted)" aria-hidden="true" />
          <input
            ref={inputRef}
            className="cmdk-input"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIdx(0);
            }}
            placeholder="Jump to page or action..."
          />
          <span className="badge badge-neutral font-mono">Esc</span>
        </div>

        <div className="cmdk-list">
          {filtered.length === 0 ? (
            <div className="text-muted text-sm" style={{ padding: 16, textAlign: 'center' }}>No matching commands.</div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`cmdk-item ${idx === activeIdx ? 'active' : ''}`}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => {
                    item.run();
                    onClose();
                  }}
                >
                  <span className="inline-actions" style={{ gap: 10 }}>
                    <Icon size={16} aria-hidden="true" />
                    <span>{item.label}</span>
                  </span>
                  <span className="text-muted" style={{ fontSize: '0.75rem' }}>{item.group}</span>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
