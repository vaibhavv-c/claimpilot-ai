import { useState } from 'react';
import {
  UploadCloud,
  MessageSquareText,
  Globe,
  ShieldCheck,
  FileCheck2,
  ClipboardList,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';

const STAGES = [
  {
    id: 'upload',
    num: 'STEP 1',
    short: 'Upload',
    icon: UploadCloud,
    title: 'Upload your purchase invoice.',
    desc: 'ClaimPilot reads your purchase document (PDF, JPG, or PNG) and identifies the product, purchase date, seller, invoice number, and any printed warranty terms.',
    previewType: 'invoice',
  },
  {
    id: 'understand',
    num: 'STEP 2',
    short: 'Understand',
    icon: MessageSquareText,
    title: 'Tell us what went wrong.',
    desc: 'The agent interprets the reported issue in plain language and identifies affected components, symptom history, and any missing details that could affect coverage.',
    previewType: 'issue',
  },
  {
    id: 'investigate',
    num: 'STEP 3',
    short: 'Investigate',
    icon: Globe,
    title: 'Your AI agent investigates.',
    desc: 'ClaimPilot searches official regional manufacturer policies via Tavily, validates domain authenticity, and runs adaptive follow-up searches if terms conflict or duration is missing.',
    previewType: 'research',
  },
  {
    id: 'verify',
    num: 'STEP 4',
    short: 'Verify',
    icon: ShieldCheck,
    title: 'Understand your coverage.',
    desc: 'Deterministic Python date arithmetic checks warranty validity separately from defect coverage, highlighting exclusions, uncertainties, and numbered citations.',
    previewType: 'verify',
  },
  {
    id: 'prepare',
    num: 'STEP 5',
    short: 'Prepare',
    icon: FileCheck2,
    title: 'Receive your claim package.',
    desc: 'Download a Warranty Claim Report PDF, review an interactive evidence checklist, and customise a factual claim email draft before sending.',
    previewType: 'prepare',
  },
  {
    id: 'track',
    num: 'STEP 6',
    short: 'Track',
    icon: ClipboardList,
    title: 'Manage your claim journey.',
    desc: 'Save products to your Digital Product Passport, store documents securely in your Vault, record manufacturer updates, and get help if a claim is rejected.',
    previewType: 'track',
  },
];

function StageVisual({ type }) {
  if (type === 'invoice') {
    return (
      <div className="card-subtle stack-sm">
        <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Illustrative Extraction Preview</div>
        <div className="kv-grid">
          <div className="kv-item"><strong>Product</strong>Samsung Galaxy S24 5G</div>
          <div className="kv-item"><strong>Model</strong>SM-S921B/DS</div>
          <div className="kv-item"><strong>Purchase Date</strong>2026-06-26</div>
          <div className="kv-item"><strong>Invoice Ref</strong>SAMPLE-INV-0418</div>
        </div>
        <span className="badge badge-success" style={{ alignSelf: 'flex-start' }}>Structured JSON validated</span>
      </div>
    );
  }
  if (type === 'issue') {
    return (
      <div className="card-subtle stack-sm">
        <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Symptom → Structured State</div>
        <p className="text-sm">&ldquo;Battery drains unusually fast and occasionally overheats during normal charging.&rdquo;</p>
        <div className="inline-actions">
          <span className="badge badge-neutral">Component: Battery</span>
          <span className="badge badge-success">Physical damage: No</span>
          <span className="badge badge-success">Liquid damage: No</span>
        </div>
      </div>
    );
  }
  if (type === 'research') {
    return (
      <div className="card-subtle stack-sm">
        <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Adaptive Source Checks</div>
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <span className="text-sm"><strong>samsung.com/in</strong> · Warranty Policy</span>
          <span className="badge badge-success">Official</span>
        </div>
        <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
          <span className="text-sm"><strong>Follow-up pass</strong> · Duration verification</span>
          <span className="badge badge-warning">Adaptive branch</span>
        </div>
      </div>
    );
  }
  if (type === 'verify') {
    return (
      <div className="card-subtle stack-sm">
        <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Warranty vs. Defect Coverage</div>
        <div className="timeline-bar" style={{ margin: '6px 0' }}><div className="timeline-fill" style={{ width: '50%' }} /></div>
        <div className="inline-actions">
          <span className="badge badge-success"><CheckCircle2 size={12} /> Window: Active</span>
          <span className="badge badge-warning"><AlertTriangle size={12} /> Inspection Required</span>
        </div>
      </div>
    );
  }
  if (type === 'prepare') {
    return (
      <div className="card-subtle stack-sm">
        <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Submission-Ready Package</div>
        <div className="inline-actions">
          <span className="badge badge-dark">Warranty Claim Report PDF</span>
          <span className="badge badge-neutral">Editable Email Draft</span>
          <span className="badge badge-neutral">Evidence Checklist</span>
        </div>
        <p className="text-sm text-muted">Grounded strictly in verified purchase facts and cited sources.</p>
      </div>
    );
  }
  return (
    <div className="card-subtle stack-sm">
      <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Claim Lifecycle Timeline</div>
      <div className="text-sm">• Draft created from Digital Product Passport</div>
      <div className="text-sm">• Investigation completed &amp; PDF saved (v1)</div>
      <div className="text-sm">• Ready for submission or rejection follow-up</div>
    </div>
  );
}

export function InteractiveRoadmap() {
  const [activeIdx, setActiveIdx] = useState(0);
  const current = STAGES[activeIdx];
  const Icon = current.icon;

  return (
    <div className="stack-md">
      <div className="roadmap-pills" role="tablist" aria-label="ClaimPilot AI investigation roadmap">
        {STAGES.map((st, idx) => (
          <button
            key={st.id}
            type="button"
            role="tab"
            aria-selected={idx === activeIdx}
            className={`roadmap-pill ${idx === activeIdx ? 'active' : ''}`}
            onClick={() => setActiveIdx(idx)}
          >
            <span className="roadmap-pill-num">{st.num}</span>
            <span className="roadmap-pill-title">{st.short}</span>
          </button>
        ))}
      </div>

      <div key={current.id} className="card fade-in">
        <div className="workspace-grid" style={{ alignItems: 'center' }}>
          <div className="stack-sm">
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
              <span className="capability-icon" aria-hidden="true">
                <Icon size={20} />
              </span>
              <span className="badge badge-neutral">{current.num} · Illustration</span>
            </div>
            <h3 style={{ fontSize: 21, fontWeight: 800, letterSpacing: '-0.02em' }}>{current.title}</h3>
            <p className="text-muted" style={{ lineHeight: 1.6 }}>{current.desc}</p>
            <div className="inline-actions mt-2">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={activeIdx === 0}
                onClick={() => setActiveIdx((i) => Math.max(0, i - 1))}
              >
                <ArrowLeft size={14} aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={activeIdx === STAGES.length - 1}
                onClick={() => setActiveIdx((i) => Math.min(STAGES.length - 1, i + 1))}
              >
                <span>Next step</span>
                <ArrowRight size={14} aria-hidden="true" />
              </button>
            </div>
          </div>
          <StageVisual type={current.previewType} />
        </div>
      </div>
    </div>
  );
}
