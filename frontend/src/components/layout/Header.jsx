import { Menu, FilePlus2 } from 'lucide-react';
import { useClaim } from '../../context/ClaimContext';

const PAGE_TITLES = {
  overview: 'Overview',
  claim: 'Warranty Claim Workspace',
  'how-it-works': 'How It Works',
  help: 'Help & Limitations',
};

export function Header({ onOpenMenu }) {
  const { activePage, startNewClaimNav, health, checkHealth } = useClaim();

  let badgeClass = 'connection-badge';
  let label = 'Checking backend...';

  if (health.status === 'disconnected') {
    badgeClass += ' disconnected';
    label = 'Backend unavailable';
  } else if (health.status === 'connected') {
    if (health.demo_mode) {
      badgeClass += ' demo';
      label = 'Connected · Demo Mode';
    } else if (health.services_ready) {
      badgeClass += ' connected';
      label = 'Backend connected';
    } else {
      badgeClass += ' partial';
      label = 'API keys missing';
    }
  }

  return (
    <header className="app-header">
      <div className="header-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onOpenMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={20} />
        </button>
        <h1 className="header-title">{PAGE_TITLES[activePage] || 'ClaimPilot AI'}</h1>
      </div>

      <div className="header-right">
        <button
          type="button"
          className={badgeClass}
          onClick={checkHealth}
          title={health.message || 'Click to re-check backend health'}
          style={{ cursor: 'pointer' }}
        >
          <span className="connection-dot" aria-hidden="true" />
          <span className="conn-label">{label}</span>
        </button>

        {activePage !== 'claim' && (
          <button type="button" className="btn btn-primary btn-sm" onClick={startNewClaimNav}>
            <FilePlus2 size={15} aria-hidden="true" />
            <span>New Claim</span>
          </button>
        )}
      </div>
    </header>
  );
}
