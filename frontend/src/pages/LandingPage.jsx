import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  FileSearch,
  Globe,
  Lock,
  Mail,
  ShieldCheck,
  Trash2,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { HeroWorkflowPreview } from '../components/landing/HeroWorkflowPreview';
import { VerticalRoadmap } from '../components/landing/VerticalRoadmap';
import { CapabilitiesExplorer } from '../components/landing/CapabilitiesExplorer';
import { useDocumentMeta } from '../hooks/useDocumentMeta';
import { useScrollReveal } from '../hooks/useScrollReveal';

const MANUAL_STEPS = [
  'Locate purchase invoices across email and folders',
  'Search manufacturer warranty policies manually',
  'Interpret regional terms and hidden exclusions',
  'Organise missing supporting evidence',
  'Write a structured claim email from scratch',
];

const CLAIMPILOT_STEPS = [
  'Upload invoice once (or reuse from Product Passport)',
  'Autonomous agent investigates official policies',
  'Review separated Warranty Window vs. Coverage',
  'Download Warranty Claim Report PDF & editable email draft',
];

const PRIVACY_TOPICS = [
  {
    id: 'account',
    icon: Lock,
    title: 'Account protection',
    desc: 'Argon2id password hashing, HttpOnly SameSite cookies, and CSRF validation on mutations.',
  },
  {
    id: 'documents',
    icon: FileSearch,
    title: 'Protected document access',
    desc: 'Uploaded files live outside public static paths, store validated re-encoded bytes, and require authenticated ownership checks.',
  },
  {
    id: 'ai',
    icon: ShieldCheck,
    title: 'External AI processing',
    desc: 'Invoices are processed via Google Gemini API strictly for structured extraction and reasoning — never locally claimed.',
  },
  {
    id: 'research',
    icon: Globe,
    title: 'Research transparency',
    desc: 'Personal invoice numbers, prices, and seller names are stripped before building Tavily web search queries.',
  },
  {
    id: 'retention',
    icon: Trash2,
    title: 'Data retention & deletion',
    desc: 'Registered accounts persist in the database until you export or delete your account. Guest sessions stay temporary.',
  },
  {
    id: 'comms',
    icon: Mail,
    title: 'User-controlled communication',
    desc: 'ClaimPilot prepares email drafts for your review. It never sends emails or files claims automatically.',
  },
];

export function LandingPage() {
  useDocumentMeta({
    title: 'Warranty claims, without the guesswork',
    description: 'Upload your invoice, describe the problem, and let ClaimPilot AI investigate warranty coverage and prepare your claim.',
  });

  const [openPrivacy, setOpenPrivacy] = useState('account');
  const [probRef, probVisible] = useScrollReveal();
  const [privRef, privVisible] = useScrollReveal();

  return (
    <>
      {/* 1. HERO SECTION */}
      <section id="home" className="lp-hero-section">
        <div className="lp-inner lp-hero-grid">
          <div className="fade-in">
            <h1 className="lp-h1">
              Warranty claims,
              <br />
              without the guesswork.
            </h1>
            <p className="lp-lead">
              Upload your invoice, describe the issue and let ClaimPilot investigate your warranty coverage.
            </p>
            <div className="lp-hero-actions">
              <Link to="/register" className="btn btn-primary btn-lg">
                <span>Start a claim</span>
                <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <Link to="/guest" className="btn btn-secondary btn-lg">
                Try a sample
              </Link>
            </div>
          </div>

          <HeroWorkflowPreview />
        </div>
      </section>

      {/* 2. THE OVERLOOKED PROBLEM (both cards fully theme-aware!) */}
      <section id="problem" className="lp-section lp-section-alt">
        <div ref={probRef} className={`lp-inner reveal ${probVisible ? 'visible' : ''}`}>
          <div className="lp-section-head">
            <div className="lp-eyebrow">The overlooked problem</div>
            <h2 className="lp-h2">A warranty should be easy to use.</h2>
            <p className="lp-lead">
              Consumers often abandon potentially valid claims because locating invoices,
              checking policies, and preparing evidence takes too much effort.
            </p>
          </div>

          <div className="problem-grid">
            <div className="compare-card">
              <div>
                <span className="badge badge-neutral">Manual process</span>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 700, marginTop: 10 }}>Fragmented &amp; slow</h3>
              </div>
              <ul className="compare-list">
                {MANUAL_STEPS.map((item) => (
                  <li key={item} className="compare-item">
                    <XCircle size={18} color="var(--error)" aria-hidden="true" style={{ flexShrink: 0 }} />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="compare-card highlight">
              <div>
                <span className="badge compare-badge">ClaimPilot workflow</span>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 700, marginTop: 10 }}>Structured &amp; evidence-backed</h3>
              </div>
              <ul className="compare-list">
                {CLAIMPILOT_STEPS.map((item) => (
                  <li key={item} className="compare-item">
                    <CheckCircle2 size={18} className="compare-item-icon" aria-hidden="true" style={{ flexShrink: 0 }} />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* 3. INTERACTIVE 4-STAGE VERTICAL ROADMAP */}
      <section id="how-it-works" className="lp-section">
        <div className="lp-inner">
          <div className="lp-section-head">
            <div className="lp-eyebrow">How it works</div>
            <h2 className="lp-h2">Four clear stages from invoice to claim.</h2>
            <p className="lp-lead">Scroll to watch the roadmap illuminate, or select any stage for details.</p>
          </div>
          <VerticalRoadmap />
        </div>
      </section>

      {/* 4. SCROLL-DRIVEN INTERACTIVE FEATURE CARD STACK */}
      <section id="features" className="lp-section-alt" style={{ scrollMarginTop: 'var(--navbar-height)' }}>
        <CapabilitiesExplorer />
      </section>

      {/* 5. PRIVACY & TRANSPARENCY (theme-aware illustration + spacious accordions) */}
      <section id="privacy" className="lp-section">
        <div ref={privRef} className={`lp-inner reveal ${privVisible ? 'visible' : ''}`}>
          <div className="lp-section-head">
            <div className="lp-eyebrow">Privacy &amp; transparency</div>
            <h2 className="lp-h2">Your documents deserve protection.</h2>
            <p className="lp-lead">Clear explanations of how ClaimPilot handles uploads, AI calls, and saved records.</p>
          </div>

          <div className="privacy-grid">
            <div className="privacy-visual">
              <div
                style={{
                  width: 56,
                  height: 56,
                  borderRadius: 16,
                  background: 'var(--privacy-visual-icon-bg)',
                  border: '1px solid var(--privacy-visual-border)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <UserCheck size={28} color="var(--privacy-visual-icon-ink)" aria-hidden="true" />
              </div>
              <div className="stack-sm">
                <h3 style={{ fontSize: '1.3rem', fontWeight: 700, color: 'var(--privacy-visual-text)' }}>
                  Honest, user-controlled AI
                </h3>
                <p style={{ color: 'var(--privacy-visual-muted)', fontSize: '0.94rem', lineHeight: 1.6 }}>
                  No fabricated citations. No guaranteed approval claims. No automatic emails sent without your explicit action.
                </p>
              </div>
              <Link to="/privacy" className="btn btn-primary btn-sm" style={{ alignSelf: 'flex-start' }}>
                Read Full Privacy Policy
              </Link>
            </div>

            <div className="privacy-accordion">
              {PRIVACY_TOPICS.map((topic) => {
                const Icon = topic.icon;
                const open = openPrivacy === topic.id;
                const panelId = `privacy-panel-${topic.id}`;
                return (
                  <div key={topic.id} className={`accordion-item ${open ? 'open' : ''}`}>
                    <button
                      type="button"
                      className="accordion-trigger"
                      aria-expanded={open}
                      aria-controls={panelId}
                      onClick={() => setOpenPrivacy(open ? null : topic.id)}
                    >
                      <span className="inline-actions" style={{ gap: 12 }}>
                        <Icon size={18} color="var(--accent-secondary)" aria-hidden="true" />
                        <span>{topic.title}</span>
                      </span>
                      <ChevronDown
                        size={18}
                        style={{
                          transform: open ? 'rotate(180deg)' : 'rotate(0deg)',
                          transition: 'transform 200ms ease',
                          flexShrink: 0,
                        }}
                        aria-hidden="true"
                      />
                    </button>
                    <div id={panelId} className="accordion-body-wrap" role="region">
                      <div className="accordion-body-inner">
                        <div className="accordion-body">{topic.desc}</div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 6. FINAL CTA */}
      <section className="lp-section lp-section-alt">
        <div className="lp-inner">
          <div className="lp-cta-box">
            <h2 className="lp-h2" style={{ color: 'var(--compare-highlight-text)' }}>Ready to investigate your warranty?</h2>
            <p style={{ color: 'var(--compare-highlight-muted)', maxWidth: '50ch', fontSize: '1.05rem' }}>
              Register a product passport for persistent tracking or test ClaimPilot immediately as a guest.
            </p>
            <div className="inline-actions" style={{ gap: 12, justifyContent: 'center' }}>
              <Link to="/register" className="btn btn-primary btn-lg">
                <span>Start a claim</span>
                <ArrowRight size={17} />
              </Link>
              <Link to="/guest" className="btn btn-secondary btn-lg">
                Try a sample
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
