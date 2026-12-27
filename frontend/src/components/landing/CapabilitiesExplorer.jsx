import { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  ClipboardList,
  Cpu,
  FileCheck2,
  FileSearch,
  Globe,
  Mail,
  Package,
  ShieldCheck,
} from 'lucide-react';

const FEATURES = [
  {
    id: 'extraction',
    icon: FileSearch,
    kicker: '01 · Invoice Intelligence',
    title: 'Intelligent Invoice Extraction',
    summary: 'Extracts brand, model, purchase date, seller, price, and printed warranty terms into validated JSON — leaving unknowns blank.',
    preview: {
      heading: 'Structured Extraction Preview',
      badge: 'Gemini Multimodal',
      rows: [
        { k: 'Product', v: 'Galaxy S24 (SM-S921B/DS)' },
        { k: 'Purchase Date', v: '2026-06-25' },
        { k: 'Seller', v: 'Authorised Retailer (verified)' },
        { k: 'Serial / IMEI', v: 'Not present — left null' },
      ],
    },
  },
  {
    id: 'research',
    icon: Cpu,
    kicker: '02 · Autonomous Research',
    title: 'Autonomous Warranty Research',
    summary: 'Plans PII-free Tavily searches across official India manufacturer domains and triggers follow-up queries on missing terms or conflicts.',
    preview: {
      heading: 'Live Policy Sources (Example)',
      badge: 'Official Domain Priority',
      rows: [
        { k: 'EV-001', v: 'samsung.com/in/support/warranty/' },
        { k: 'Query Safety', v: 'Invoice # & price stripped' },
        { k: 'Cache Status', v: 'Singleflight public policy cache' },
        { k: 'Verification', v: 'Primary vs. secondary labelled' },
      ],
    },
  },
  {
    id: 'passport',
    icon: Package,
    kicker: '03 · Product Passport',
    title: 'Digital Product Passport',
    summary: 'Store products once in the database with masked serials, Vault documents, service history, and dynamic expiry tracking.',
    preview: {
      heading: 'Product Passport Record',
      badge: 'Persistent Database',
      rows: [
        { k: 'Serial Number', v: '****7821 (masked)' },
        { k: 'Warranty Status', v: 'Active · computed dynamically' },
        { k: 'Vault Reuse', v: 'Attach saved invoice to claims' },
        { k: 'Reminder Export', v: '.ics calendar download' },
      ],
    },
  },
  {
    id: 'assessment',
    icon: ShieldCheck,
    kicker: '04 · Coverage Intelligence',
    title: 'Evidence-Based Assessment',
    summary: 'Separates Warranty Window (Active/Expired) from Preliminary Defect Coverage with numbered source citations and no fake probabilities.',
    preview: {
      heading: 'Grounded Coverage Summary',
      badge: 'Citation-Checked',
      rows: [
        { k: 'Warranty Window', v: 'Active (Asia/Kolkata date math)' },
        { k: 'Reported Issue', v: 'Separated from verified facts' },
        { k: 'Exclusions', v: 'Checked against official clauses' },
        { k: 'Approval %', v: 'Never fabricated or guessed' },
      ],
    },
  },
  {
    id: 'documents',
    icon: FileCheck2,
    kicker: '05 · Claim Package',
    title: 'Warranty Claim Report PDF and Email',
    summary: 'Produces a print-ready Warranty Claim Report PDF with clickable citations alongside an editable, factual support email draft.',
    preview: {
      heading: 'Claim Package Output',
      badge: 'PDF + Email Draft',
      rows: [
        { k: 'PDF Report', v: 'Warranty Claim Report PDF' },
        { k: 'Email Draft', v: 'Editable subject & body' },
        { k: 'Citations', v: 'Clickable retrieved source URLs' },
        { k: 'Control', v: 'You review before sending' },
      ],
    },
  },
  {
    id: 'tracking',
    icon: ClipboardList,
    kicker: '06 · Lifecycle Management',
    title: 'Claim Tracking and Follow-up Assistance',
    summary: 'Track claims across 11 lifecycle states, save checklists, record manufacturer responses, and get factual rejection analysis.',
    preview: {
      heading: 'Claim Timeline & Recovery',
      badge: '11 Lifecycle States',
      rows: [
        { k: 'Progress', v: 'Draft → Assessed → Resolved' },
        { k: 'Audit Trail', v: 'System vs. user events separated' },
        { k: 'Rejection Help', v: 'Analyses stated reasons factually' },
        { k: 'Versioning', v: 'Preserves report snapshots' },
      ],
    },
  },
];

export function CapabilitiesExplorer() {
  const wrapperRef = useRef(null);
  const [activeIdx, setActiveIdx] = useState(0);
  const [progressPct, setProgressPct] = useState(16);

  useEffect(() => {
    let rafId = 0;
    const onScrollUpdate = () => {
      rafId = 0;
      const el = wrapperRef.current;
      if (!el) return;
      // Only map scroll progress when desktop sticky layout is active
      if (window.innerWidth <= 1024) return;
      const rect = el.getBoundingClientRect();
      const scrollable = Math.max(1, rect.height - window.innerHeight);
      const raw = Math.max(0, Math.min(1, -rect.top / scrollable));
      const idx = Math.min(FEATURES.length - 1, Math.floor(raw * FEATURES.length));
      setActiveIdx(idx);
      setProgressPct(Math.max(16, Math.round(raw * 100)));
    };
    const handleScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(onScrollUpdate);
    };
    onScrollUpdate();
    window.addEventListener('scroll', handleScroll, { passive: true });
    window.addEventListener('resize', handleScroll, { passive: true });
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', handleScroll);
      window.removeEventListener('resize', handleScroll);
    };
  }, []);

  const current = FEATURES[activeIdx] || FEATURES[0];
  const PreviewIcon = current.icon;

  const selectStage = (idx) => {
    setActiveIdx(idx);
    setProgressPct(Math.round(((idx + 1) / FEATURES.length) * 100));
  };

  return (
    <div ref={wrapperRef} className="feat-scroll-wrapper" aria-label="Interactive ClaimPilot AI capabilities">
      <div className="feat-sticky-stage">
        <div className="feat-stage-inner">
          <div className="feat-stage-head">
            <div style={{ maxWidth: 640 }}>
              <div className="lp-eyebrow">Capabilities</div>
              <h2 className="lp-h2">Built for the complete claim lifecycle.</h2>
            </div>

            <div className="feat-progress-bar">
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                <span>Feature {activeIdx + 1} of {FEATURES.length}</span>
                <span>{Math.round(((activeIdx + 1) / FEATURES.length) * 100)}%</span>
              </div>
              <div className="feat-progress-track" aria-hidden="true">
                <div className="feat-progress-fill" style={{ width: `${progressPct}%` }} />
              </div>
            </div>
          </div>

          <div className="feat-deck-grid">
            <div className="feat-card-stack" role="tablist" aria-label="ClaimPilot features">
              {FEATURES.map((feat, idx) => {
                const distance = Math.abs(idx - activeIdx);
                const isActive = idx === activeIdx;
                const stateClass = isActive ? 'active' : distance === 1 ? 'neighbor' : 'distant';
                const Icon = feat.icon;
                return (
                  <button
                    key={feat.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={`feat-stack-card ${stateClass}`}
                    onClick={() => selectStage(idx)}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
                      <span className="inline-actions" style={{ gap: 10 }}>
                        <Icon size={17} color={isActive ? 'var(--accent-secondary)' : 'var(--text-muted)'} aria-hidden="true" />
                        <strong style={{ fontSize: '0.96rem', fontWeight: 650 }}>{feat.title}</strong>
                      </span>
                      <span className="font-mono" style={{ fontSize: '0.72rem', opacity: 0.7 }}>
                        {String(idx + 1).padStart(2, '0')}
                      </span>
                    </div>
                    {isActive && <p className="feat-stack-desc fade-in">{feat.summary}</p>}
                  </button>
                );
              })}
            </div>

            <div key={current.id} className="feat-preview-stage feat-preview-enter" role="tabpanel">
              <div className="stack-sm">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                  <span className="lp-eyebrow" style={{ marginBottom: 0 }}>{current.kicker}</span>
                  <span className="badge badge-success">
                    <CheckCircle2 size={12} aria-hidden="true" />
                    {current.preview.badge}
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 4 }}>
                  <span
                    style={{
                      width: 44,
                      height: 44,
                      borderRadius: 12,
                      background: 'var(--accent-soft)',
                      border: '1px solid var(--accent-border)',
                      color: 'var(--accent-secondary)',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      flexShrink: 0,
                    }}
                    aria-hidden="true"
                  >
                    <PreviewIcon size={22} />
                  </span>
                  <div>
                    <h3 style={{ fontSize: '1.25rem', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>
                      {current.title}
                    </h3>
                    <p className="text-muted text-sm">{current.preview.heading}</p>
                  </div>
                </div>
              </div>

              <div className="feat-preview-mock stack-sm">
                {current.preview.rows.map((row, rowIdx) => (
                  <div
                    key={row.k}
                    className="feat-stagger-row"
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 12,
                      padding: '10px 12px',
                      borderRadius: 'var(--radius-sm)',
                      background: 'var(--surface-subtle)',
                      border: '1px solid var(--border-subtle)',
                      fontSize: '0.88rem',
                      animationDelay: `${120 + rowIdx * 120}ms`,
                    }}
                  >
                    <span className="text-muted" style={{ fontWeight: 500 }}>{row.k}</span>
                    <strong style={{ color: 'var(--text)', textAlign: 'right' }}>{row.v}</strong>
                  </div>
                ))}
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                <span className="inline-actions" style={{ gap: 6 }}>
                  {current.id === 'research' ? <Globe size={14} /> : current.id === 'documents' ? <Mail size={14} /> : <ShieldCheck size={14} />}
                  Illustrative product preview
                </span>
                <span>Scroll or select a card</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
