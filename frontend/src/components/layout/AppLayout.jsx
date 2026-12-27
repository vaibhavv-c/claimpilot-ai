import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell,
  ClipboardList,
  FilePlus2,
  FlaskConical,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Radio,
  Search,
  Settings,
} from 'lucide-react';
import { Logo } from '../common/Logo';
import { ThemeToggle } from '../common/ThemeToggle';
import { CommandPalette } from '../common/CommandPalette';
import { useAuth } from '../../context/AuthContext';
import { useClaim } from '../../context/ClaimContext';
import { useTheme } from '../../context/ThemeContext';
import { getCommandShortcutLabel } from '../../utils/platform';

const TITLE_MAP = {
  '/dashboard': 'Overview',
  '/products': 'My Products',
  '/products/new': 'Add Product',
  '/claims': 'My Claims',
  '/claims/new': 'New Claim',
  '/vault': 'Documents',
  '/reminders': 'Reminders',
  '/settings': 'Settings',
  '/guest': 'Guest Demo',
};

function isMobileViewport() {
  return typeof window !== 'undefined' && window.innerWidth <= 900;
}

export function AppLayout({ children }) {
  const { user, isAuthenticated, logout } = useAuth();
  const { health, checkHealth } = useClaim();
  const { resolved } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem('cp_sidebar_collapsed') === '1';
    } catch {
      return false;
    }
  });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [cmdkOpen, setCmdkOpen] = useState(false);
  const toggleBtnRef = useRef(null);
  const sidebarRef = useRef(null);
  const shortcutLabel = getCommandShortcutLabel();

  const isGuestMode = !isAuthenticated && location.pathname === '/guest';

  // Single accessible toggle: collapses completely on desktop (0px), opens drawer on mobile
  const handleToggleSidebar = () => {
    if (isMobileViewport()) {
      setMobileOpen((prev) => !prev);
      return;
    }
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('cp_sidebar_collapsed', next ? '1' : '0');
      } catch {
        // ignore storage restrictions
      }
      return next;
    });
  };

  // Sync inert attribute so closed sidebar links are NEVER keyboard-focusable
  useEffect(() => {
    const el = sidebarRef.current;
    if (!el) return;
    const isHiddenDesktop = collapsed && !isMobileViewport();
    const isHiddenMobile = !mobileOpen && isMobileViewport();
    if (isHiddenDesktop || isHiddenMobile) {
      el.setAttribute('inert', '');
    } else {
      el.removeAttribute('inert');
    }
  }, [collapsed, mobileOpen]);

  // Global Cmd/Ctrl+K shortcut & Escape for mobile drawer
  useEffect(() => {
    const onKey = (e) => {
      if (!isGuestMode && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdkOpen((o) => !o);
      } else if (e.key === 'Escape' && mobileOpen) {
        setMobileOpen(false);
        toggleBtnRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen, isGuestMode]);

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  const pageTitle =
    TITLE_MAP[location.pathname] ||
    (location.pathname.startsWith('/products/')
      ? 'Product Passport'
      : location.pathname.startsWith('/claims/')
        ? 'Claim Detail'
        : 'ClaimPilot AI');

  const isDemo = health.status === 'connected' && health.demo_mode;
  const isLiveReady = health.status === 'connected' && !health.demo_mode && health.services_ready;
  let badgeClass = 'connection-badge';
  let badgeLabel = 'Checking';
  if (health.status === 'disconnected') {
    badgeClass += ' disconnected';
    badgeLabel = 'Offline';
  } else if (isDemo) {
    badgeClass += ' demo';
    badgeLabel = 'Demo';
  } else if (isLiveReady) {
    badgeClass += ' connected';
    badgeLabel = 'Live AI';
  } else {
    badgeClass += ' partial';
    badgeLabel = 'Setup';
  }

  // Simplified Guest Mode shell: zero sidebar, zero hamburger, zero clutter
  if (isGuestMode) {
    return (
      <div className="guest-shell">
        <a href="#workspace-main" className="skip-link">Skip to content</a>
        <header className="app-topbar">
          <div className="inline-actions" style={{ gap: 12 }}>
            <Link to="/" style={{ textDecoration: 'none' }} aria-label="ClaimPilot AI Home">
              <Logo dark={resolved === 'dark'} size={28} />
            </Link>
            <span className="badge badge-warning">Guest Demo</span>
          </div>
          <div className="inline-actions" style={{ gap: 8 }}>
            <button type="button" className={badgeClass} onClick={checkHealth} title={health.message} style={{ cursor: 'pointer' }}>
              <span className="connection-dot" aria-hidden="true" />
              <span className="conn-label">{badgeLabel}</span>
            </button>
            <ThemeToggle />
            <Link to="/login" className="btn btn-secondary btn-sm">Sign in</Link>
            <Link to="/register" className="btn btn-primary btn-sm">Save account</Link>
          </div>
        </header>
        {isDemo && (
          <div className="demo-banner" role="status">
            <FlaskConical size={15} />
            <span><strong>DEMO MODE</strong> — Synthetic fixtures active.</span>
          </div>
        )}
        <main id="workspace-main" className="guest-scroll-area">
          <div className="guest-inner">{children}</div>
        </main>
      </div>
    );
  }

  const closeMobile = () => setMobileOpen(false);
  const sidebarIsOpen = isMobileViewport() ? mobileOpen : !collapsed;

  return (
    <div className={`app-grid-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <a href="#workspace-main" className="skip-link">Skip to content</a>

      <div
        className={`sidebar-backdrop ${mobileOpen ? 'mobile-open' : ''}`}
        onClick={closeMobile}
        aria-hidden="true"
      />

      <aside
        ref={sidebarRef}
        className={`app-sidebar ${mobileOpen ? 'mobile-open' : ''}`}
        aria-label="Workspace sidebar"
        aria-hidden={collapsed && !mobileOpen}
      >
        <div className="sidebar-top">
          <Link to={isAuthenticated ? '/dashboard' : '/'} style={{ textDecoration: 'none' }} onClick={closeMobile} title="ClaimPilot AI">
            <Logo dark size={26} />
          </Link>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-group-label">Workspace</div>
          <NavLink to="/dashboard" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <LayoutDashboard size={17} /> <span>Overview</span>
          </NavLink>
          <NavLink to="/products" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <Package size={17} /> <span>My Products</span>
          </NavLink>
          <NavLink to="/claims" end className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <ClipboardList size={17} /> <span>My Claims</span>
          </NavLink>
          <NavLink to="/claims/new" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <FilePlus2 size={17} /> <span>New Claim</span>
          </NavLink>
          <NavLink to="/vault" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <FolderOpen size={17} /> <span>Documents</span>
          </NavLink>

          <div className="sidebar-group-label">Management</div>
          <NavLink to="/reminders" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <Bell size={17} /> <span>Reminders</span>
          </NavLink>
          <NavLink to="/settings" className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`} onClick={closeMobile}>
            <Settings size={17} /> <span>Settings</span>
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <div className={`sidebar-mode-dot ${isDemo ? 'demo' : isLiveReady ? 'live' : ''}`} title={health.message}>
            {isDemo ? <FlaskConical size={15} /> : <Radio size={15} />}
            <span>{isDemo ? 'DEMO MODE' : isLiveReady ? 'Live AI Ready' : 'Offline / Setup'}</span>
          </div>

          {isAuthenticated ? (
            <button type="button" className="sidebar-link" onClick={handleLogout}>
              <LogOut size={16} /> <span>Sign out ({user?.full_name?.split(' ')[0]})</span>
            </button>
          ) : (
            <Link to="/login" className="btn btn-primary btn-sm" style={{ width: '100%' }}>
              Sign in
            </Link>
          )}
        </div>
      </aside>

      <div className="app-main-col">
        <header className="app-topbar">
          <div className="inline-actions" style={{ gap: 10, minWidth: 0 }}>
            <button
              ref={toggleBtnRef}
              type="button"
              className="icon-btn"
              onClick={handleToggleSidebar}
              aria-label={sidebarIsOpen ? 'Collapse navigation sidebar' : 'Expand navigation sidebar'}
              aria-expanded={sidebarIsOpen}
              title={sidebarIsOpen ? 'Collapse sidebar' : 'Expand sidebar'}
            >
              {sidebarIsOpen ? <PanelLeftClose size={17} /> : <PanelLeftOpen size={17} />}
            </button>
            <h1 style={{ fontSize: '1.05rem', fontWeight: 700, letterSpacing: 'var(--tracking-snug)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {pageTitle}
            </h1>
          </div>

          <div className="inline-actions" style={{ gap: 8 }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm pub-hide-mobile"
              onClick={() => setCmdkOpen(true)}
              aria-label={`Open quick jump (${shortcutLabel})`}
              style={{ color: 'var(--text-secondary)' }}
            >
              <Search size={14} /> <span>Quick jump</span> <span className="shortcut-hint">{shortcutLabel}</span>
            </button>
            <button type="button" className={badgeClass} onClick={checkHealth} title={health.message} style={{ cursor: 'pointer' }}>
              <span className="connection-dot" aria-hidden="true" />
              <span className="conn-label">{badgeLabel}</span>
            </button>
            <ThemeToggle />
          </div>
        </header>

        {isDemo && (
          <div className="demo-banner" role="status">
            <FlaskConical size={15} />
            <span><strong>DEMO MODE</strong> — Synthetic fixtures active.</span>
          </div>
        )}

        <main id="workspace-main" className="app-scroll-area">
          <div className="app-inner">{children}</div>
        </main>
      </div>

      <CommandPalette open={cmdkOpen} onClose={() => { setCmdkOpen(false); }} />
    </div>
  );
}
