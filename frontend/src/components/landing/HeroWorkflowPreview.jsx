import { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  FileCheck2,
  FileText,
  Globe,
  Mail,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';

const LOOP_MS = 2800;
const STAGES = [
  { id: 'invoice', label: 'Invoice' },
  { id: 'product', label: 'Identify' },
  { id: 'research', label: 'Research' },
  { id: 'assess', label: 'Assess' },
  { id: 'package', label: 'Package' },
];

function StageBody({ index }) {
  if (index === 0) {
    return (
      <div className="stack-sm fade-in" style={{ position: 'relative' }}>
        <div className="scan-line" aria-hidden="true" />
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <span className="inline-actions"><FileText size={16} color="var(--accent-secondary)" /> <strong>Tax Invoice PDF</strong></span>
          <span className="badge badge-neutral">Scanning fields</span>
        </div>
        <div className="card" style={{ padding: 14 }}>
          <div className="kv-grid">
            <div className="kv-item"><strong>Item</strong>Samsung Galaxy S24</div>
            <div className="kv-item"><strong>Date</strong>2026-06-26</div>
            <div className="kv-item"><strong>Invoice</strong>SAMPLE-0418</div>
            <div className="kv-item"><strong>Amount</strong>INR 74,999</div>
          </div>
        </div>
        <p className="text-sm text-muted">Multimodal extraction isolates purchase facts from untrusted document text.</p>
      </div>
    );
  }
  if (index === 1) {
    return (
      <div className="stack-sm fade-in">
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <strong>Structured Product Card</strong>
          <span className="badge badge-success">Verified</span>
        </div>
        <div className="card" style={{ padding: 16 }}>
          <div style={{ fontWeight: 700, fontSize: 15 }}>Samsung Galaxy S24 5G</div>
          <div className="text-sm text-muted mt-2">Model: SM-S921B/DS · Category: Smartphone · Region: India</div>
          <div className="inline-actions mt-3">
            <span className="badge badge-neutral">Component: Battery</span>
            <span className="badge badge-neutral">No physical damage</span>
          </div>
        </div>
        <p className="text-sm text-muted">Ready for context-aware policy queries without sending personal invoice IDs.</p>
      </div>
    );
  }
  if (index === 2) {
    return (
      <div className="stack-sm fade-in">
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <span className="inline-actions"><Globe size={16} color="var(--info)" /> <strong>Live Policy Research</strong></span>
          <span className="badge badge-info">Official sources</span>
        </div>
        <div className="card" style={{ padding: 12 }}>
          <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
            <strong className="text-sm">samsung.com/in/support/warranty</strong>
            <span className="badge badge-success">Official</span>
          </div>
          <p className="text-sm text-muted mt-2">Checks regional terms, battery coverage, and exclusion clauses.</p>
        </div>
        <div className="card" style={{ padding: 12 }}>
          <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
            <strong className="text-sm">Adaptive follow-up pass</strong>
            <span className="badge badge-warning">Conflict check</span>
          </div>
        </div>
      </div>
    );
  }
  if (index === 3) {
    return (
      <div className="stack-sm fade-in">
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <span className="inline-actions"><ShieldCheck size={16} color="var(--success)" /> <strong>Warranty Assessment</strong></span>
          <span className="badge badge-success">Active Window</span>
        </div>
        <div className="card" style={{ padding: 14 }}>
          <div className="timeline-bar" style={{ margin: '2px 0 10px' }}>
            <div className="timeline-fill" style={{ width: '50%' }} />
          </div>
          <div className="inline-actions" style={{ justifyContent: 'space-between', fontSize: 12.5 }}>
            <span>Start: 2026-06-26</span>
            <strong>183d left</strong>
            <span>End: 2027-06-26</span>
          </div>
          <div className="inline-actions mt-3">
            <span className="badge badge-success"><CheckCircle2 size={12} /> Proof ready</span>
            <span className="badge badge-warning"><AlertTriangle size={12} /> Inspection needed</span>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className="stack-sm fade-in">
      <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
        <span className="inline-actions"><FileCheck2 size={16} color="var(--accent-secondary)" /> <strong>Claim Package Ready</strong></span>
        <span className="badge badge-dark">Submission-ready</span>
      </div>
      <div className="form-grid">
        <div className="card" style={{ padding: 12 }}>
          <FileText size={16} color="var(--accent-secondary)" />
          <div style={{ fontWeight: 700, fontSize: 13.5, marginTop: 6 }}>Warranty Claim Report PDF</div>
          <div className="text-muted" style={{ fontSize: 12 }}>Citations + checklist</div>
        </div>
        <div className="card" style={{ padding: 12 }}>
          <Mail size={16} color="var(--info)" />
          <div style={{ fontWeight: 700, fontSize: 13.5, marginTop: 6 }}>Email Draft</div>
          <div className="text-muted" style={{ fontSize: 12 }}>Editable &amp; factual</div>
        </div>
      </div>
      <p className="text-sm text-muted">Review, copy, download, and stay in control before sending.</p>
    </div>
  );
}

export function HeroWorkflowPreview() {
  const containerRef = useRef(null);
  const [stageIdx, setStageIdx] = useState(0);
  const [paused, setPaused] = useState(() => {
    if (typeof window === 'undefined') return false;
    return Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  });
  const [hoverPaused, setHoverPaused] = useState(false);
  const [inView, setInView] = useState(true);
  const [tabVisible, setTabVisible] = useState(true);

  useEffect(() => {
    const node = containerRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      (entries) => setInView(entries.some((e) => e.isIntersecting)),
      { threshold: 0.2 }
    );
    obs.observe(node);
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    const onVis = () => setTabVisible(!document.hidden);
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  useEffect(() => {
    if (paused || hoverPaused || !inView || !tabVisible) return;
    const id = window.setInterval(() => {
      setStageIdx((prev) => (prev + 1) % STAGES.length);
    }, LOOP_MS);
    return () => window.clearInterval(id);
  }, [paused, hoverPaused, inView, tabVisible]);

  const progress = ((stageIdx + 1) / STAGES.length) * 100;

  return (
    <div
      ref={containerRef}
      className="hero-demo"
      onMouseEnter={() => setHoverPaused(true)}
      onMouseLeave={() => setHoverPaused(false)}
      aria-label="Illustrative product workflow preview"
    >
      <div className="hero-demo-bar">
        <span className="badge badge-neutral">Illustrative preview</span>
        <div className="inline-actions" style={{ gap: 6 }}>
          <button
            type="button"
            className="icon-btn"
            style={{ width: 30, height: 30 }}
            onClick={() => setPaused((p) => !p)}
            aria-label={paused ? 'Play preview animation' : 'Pause preview animation'}
          >
            {paused ? <Play size={14} /> : <Pause size={14} />}
          </button>
          <button
            type="button"
            className="icon-btn"
            style={{ width: 30, height: 30 }}
            onClick={() => setStageIdx(0)}
            aria-label="Replay preview from start"
          >
            <RotateCcw size={14} />
          </button>
        </div>
      </div>

      <div className="hero-demo-stages" role="tablist" aria-label="Preview stages">
        {STAGES.map((st, idx) => (
          <button
            key={st.id}
            type="button"
            role="tab"
            aria-selected={idx === stageIdx}
            className={`hero-stage-tab ${idx === stageIdx ? 'active' : ''}`}
            onClick={() => setStageIdx(idx)}
          >
            {st.label}
          </button>
        ))}
      </div>

      <div className="hero-demo-canvas">
        <StageBody index={stageIdx} />
      </div>

      <div className="hero-progress-track" aria-hidden="true">
        <div className="hero-progress-fill" style={{ width: `${progress}%` }} />
      </div>
    </div>
  );
}
