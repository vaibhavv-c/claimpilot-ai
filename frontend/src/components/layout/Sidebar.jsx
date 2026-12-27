import { LayoutDashboard, FilePlus2, Workflow, ShieldAlert, X, FlaskConical, Radio } from 'lucide-react';
import { Logo } from '../common/Logo';
import { useClaim } from '../../context/ClaimContext';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'claim', label: 'New Claim', icon: FilePlus2 },
  { id: 'how-it-works', label: 'How It Works', icon: Workflow },
  { id: 'help', label: 'Help & Limitations', icon: ShieldAlert },
];

export function Sidebar({ isOpen, onClose }) {
  const { activePage, setActivePage, health } = useClaim();

  const handleNav = (id) => {
    setActivePage(id);
    onClose?.();
  };

  const isDemo = health.status === 'connected' && health.demo_mode;
  const isLiveReady = health.status === 'connected' && !health.demo_mode && health.services_ready;

  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? 'open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? 'open' : ''}`} aria-label="Main navigation">
        <div className="sidebar-brand">
          <Logo dark size={32} />
          <button
            type="button"
            className="mobile-close-btn"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                className={`sidebar-link ${active ? 'active' : ''}`}
                onClick={() => handleNav(item.id)}
                aria-current={active ? 'page' : undefined}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className={`mode-pill ${isDemo ? 'demo' : isLiveReady ? 'live' : ''}`}>
            {isDemo ? (
              <>
                <FlaskConical size={14} aria-hidden="true" />
                <span>DEMO MODE</span>
              </>
            ) : isLiveReady ? (
              <>
                <Radio size={14} aria-hidden="true" />
                <span>Live AI Mode</span>
              </>
            ) : (
              <>
                <Radio size={14} aria-hidden="true" />
                <span>{health.status === 'connected' ? 'Setup Incomplete' : 'Offline Mode'}</span>
              </>
            )}
          </div>
          <p className="sidebar-disclaimer">
            India-focused warranty research assistant. Know your warranty. Claim with confidence.
          </p>
        </div>
      </aside>
    </>
  );
}
