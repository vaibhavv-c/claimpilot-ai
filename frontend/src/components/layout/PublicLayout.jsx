import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { Logo } from '../common/Logo';
import { ThemeToggle } from '../common/ThemeToggle';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';

const HOME_SECTIONS = [
  { id: 'home', label: 'Home' },
  { id: 'how-it-works', label: 'How It Works' },
  { id: 'features', label: 'Features' },
  { id: 'privacy', label: 'Privacy' },
];

export function PublicLayout({ children }) {
  const { isAuthenticated } = useAuth();
  const { resolved } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();

  const [scrolled, setScrolled] = useState(false);
  const [activeSection, setActiveSection] = useState('home');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [footerVisible, setFooterVisible] = useState(true);
  const menuBtnRef = useRef(null);
  const footerRef = useRef(null);

  const isLanding = location.pathname === '/';

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 18);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // Section-aware active navbar highlighting
  useEffect(() => {
    if (!isLanding || typeof IntersectionObserver === 'undefined') return;
    const elements = HOME_SECTIONS.map((s) => document.getElementById(s.id)).filter(Boolean);
    if (elements.length === 0) return;

    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target?.id) {
          setActiveSection(visible[0].target.id);
        }
      },
      { rootMargin: '-22% 0px -45% 0px', threshold: [0.05, 0.25, 0.5] }
    );
    elements.forEach((el) => obs.observe(el));
    return () => obs.disconnect();
  }, [isLanding]);

  // Pause travelling-light footer wordmark animation when off-screen
  useEffect(() => {
    const el = footerRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      ([entry]) => setFooterVisible(entry.isIntersecting),
      { threshold: 0.05 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setDrawerOpen(false);
        menuBtnRef.current?.focus();
      }
    };
    const onResize = () => {
      if (isLanding && window.innerWidth > 820) {
        setDrawerOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('resize', onResize);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', onResize);
    };
  }, [drawerOpen, isLanding]);

  const handleSectionClick = (e, id) => {
    e.preventDefault();
    setDrawerOpen(false);
    if (!isLanding) {
      navigate('/');
      window.setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
      }, 120);
      return;
    }
    setActiveSection(id);
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <div className={`public-shell ${isLanding ? 'pub-home-shell' : ''}`.trim()}>
      <a href="#main-content" className="skip-link">Skip to content</a>

      <header className={`public-nav ${scrolled ? 'scrolled' : ''}`}>
        <Link to="/" className={isLanding ? 'pub-home-brand' : undefined} style={{ textDecoration: 'none' }} aria-label="ClaimPilot AI Home">
          <Logo dark={resolved === 'dark'} size={30} />
        </Link>

        <nav className="public-nav-center" aria-label="Primary navigation">
          {HOME_SECTIONS.map((sec) => {
            const active = isLanding ? activeSection === sec.id : location.pathname === `/${sec.id}`;
            return (
              <a
                key={sec.id}
                href={`/#${sec.id}`}
                className={`pub-nav-link ${active ? 'active' : ''}`}
                aria-current={active ? 'page' : undefined}
                onClick={(e) => handleSectionClick(e, sec.id)}
              >
                {sec.label}
              </a>
            );
          })}
        </nav>

        <div className="public-nav-actions">
          <ThemeToggle />
          {isAuthenticated ? (
            <Link to="/dashboard" className="btn btn-primary btn-sm pub-hide-mobile">Dashboard</Link>
          ) : (
            <>
              <Link to="/login" className="btn btn-secondary btn-sm pub-hide-mobile">Login</Link>
              <Link to="/register" className="btn btn-primary btn-sm pub-hide-mobile">Start a Claim</Link>
            </>
          )}
          <button
            ref={menuBtnRef}
            type="button"
            className="icon-btn pub-mobile-toggle"
            onClick={() => setDrawerOpen(true)}
            aria-label="Open site navigation menu"
            aria-expanded={drawerOpen}
          >
            <Menu size={18} />
          </button>
        </div>
      </header>

      {drawerOpen && (
        <>
          <div className="pub-drawer-backdrop" onClick={() => setDrawerOpen(false)} aria-hidden="true" />
          <div className="pub-drawer" role="dialog" aria-modal="true" aria-label="Mobile menu">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <Logo dark={resolved === 'dark'} size={28} />
              <button type="button" className="icon-btn" onClick={() => setDrawerOpen(false)} aria-label="Close menu">
                <X size={18} />
              </button>
            </div>
            {HOME_SECTIONS.map((sec) => (
              <a key={sec.id} href={`/#${sec.id}`} className="pub-nav-link" onClick={(e) => handleSectionClick(e, sec.id)}>
                {sec.label}
              </a>
            ))}
            <NavLink to="/guest" className="pub-nav-link" onClick={() => setDrawerOpen(false)}>Guest Demo</NavLink>
            <NavLink to="/privacy" className="pub-nav-link" onClick={() => setDrawerOpen(false)}>Privacy Policy</NavLink>
            <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', gap: 8 }}>
              {isAuthenticated ? (
                <Link to="/dashboard" className="btn btn-primary" onClick={() => setDrawerOpen(false)}>Dashboard</Link>
              ) : (
                <>
                  <Link to="/login" className="btn btn-secondary" onClick={() => setDrawerOpen(false)}>Login</Link>
                  <Link to="/register" className="btn btn-primary" onClick={() => setDrawerOpen(false)}>Start a Claim</Link>
                </>
              )}
            </div>
          </div>
        </>
      )}

      <main id="main-content" style={{ flex: 1 }}>
        {children}
      </main>

      <footer ref={footerRef} className="public-footer">
        <div className="public-footer-inner">
          <div className="footer-top-row">
            <div className="stack-sm" style={{ maxWidth: 360 }}>
              <Logo dark={resolved === 'dark'} size={28} />
              <p className="text-sm text-muted">
                Warranty claims, without the guesswork. Evidence-backed research and claim preparation built for India.
              </p>
            </div>

            <nav className="footer-links" aria-label="Footer navigation">
              <a href="/#problem" onClick={(e) => handleSectionClick(e, 'problem')}>About</a>
              <a href="/#features" onClick={(e) => handleSectionClick(e, 'features')}>Features</a>
              <Link to="/privacy">Privacy Policy</Link>
              <Link to="/privacy#terms">Terms &amp; Conditions</Link>
            </nav>
          </div>

          <div className="footer-mid-row">
            <span>© 2026 ClaimPilot AI. Preliminary assistance only — not legal advice.</span>
            <Link to="/guest" style={{ textDecoration: 'none', fontWeight: 600, color: 'var(--accent-secondary)' }}>
              Try Guest Demo
            </Link>
          </div>

          <div className="footer-wordmark-wrap">
            <span className={`footer-wordmark ${footerVisible ? '' : 'paused'}`}>
              ClaimPilot
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
