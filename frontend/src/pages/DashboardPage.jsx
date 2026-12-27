import {
  ArrowRight,
  FileSearch,
  Globe,
  Cpu,
  FileCheck2,
  AlertTriangle,
  FlaskConical,
  Sparkles,
} from 'lucide-react';
import { HeroIllustration } from '../components/common/HeroIllustration';
import { useClaim } from '../context/ClaimContext';

const FOUR_STEPS = [
  {
    num: '01',
    title: 'Upload invoice',
    desc: 'Provide a PDF, JPG, or PNG receipt — or try our visibly labelled synthetic sample invoice live.',
  },
  {
    num: '02',
    title: 'AI investigation',
    desc: 'The autonomous agent resolves product identity, searches official policies, verifies sources, and branches adaptively.',
  },
  {
    num: '03',
    title: 'Eligibility assessment',
    desc: 'Warranty window (active/expired) and defect coverage are evaluated separately with traceable citations.',
  },
  {
    num: '04',
    title: 'Claim preparation',
    desc: 'Download a professional PDF report, review the evidence checklist, and customise your support email draft.',
  },
];

const CAPABILITIES = [
  {
    icon: FileSearch,
    title: 'Intelligent invoice understanding',
    desc: 'Gemini extracts structured purchase facts, flags ambiguities, and tracks which fields you manually edit.',
  },
  {
    icon: Globe,
    title: 'Live manufacturer policy research',
    desc: 'Tavily retrieves official regional warranty policies, checks domain authenticity, and flags source conflicts.',
  },
  {
    icon: Cpu,
    title: 'Adaptive agent decisions',
    desc: 'Branches dynamically for missing durations, unclear models, accidental damage, conflicts, and expired warranties.',
  },
  {
    icon: FileCheck2,
    title: 'Evidence-backed claim preparation',
    desc: 'Produces a downloadable ReportLab PDF, interactive readiness checklist, calendar reminder, and editable email draft.',
  },
];

export function DashboardPage() {
  const { startNewClaimNav, setActivePage, loadSampleLiveClaim, health, loading } = useClaim();

  const handleTrySampleLive = async () => {
    setActivePage('claim');
    await loadSampleLiveClaim();
  };

  return (
    <div className="stack-lg">
      {health.status === 'disconnected' && (
        <div className="alert alert-error" role="alert">
          <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            <div className="alert-title">Backend server is currently unreachable</div>
            <div>{health.message} Start the FastAPI server on port 8000 to upload invoices and launch the agent.</div>
          </div>
        </div>
      )}

      {health.status === 'connected' && !health.demo_mode && !health.services_ready && (
        <div className="alert alert-warning" role="status">
          <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            <div className="alert-title">Backend API configuration needed</div>
            <div>{health.message}</div>
          </div>
        </div>
      )}

      {health.status === 'connected' && health.demo_mode && (
        <div className="alert alert-warning" role="status">
          <FlaskConical size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            <div className="alert-title">Offline Demo Mode is enabled</div>
            <div>
              ClaimPilot AI is running with <code>DEMO_MODE=true</code> using clearly labelled synthetic fixtures.
            </div>
          </div>
        </div>
      )}

      {/* Hero Section */}
      <section className="hero dark-surface">
        <div>
          <div className="hero-eyebrow">
            <Sparkles size={14} aria-hidden="true" />
            <span>Your Autonomous AI Warranty Claim Assistant</span>
          </div>
          <h2 className="hero-title">Warranty claims, without the guesswork.</h2>
          <p className="hero-desc">
            ClaimPilot AI investigates your product warranty, researches applicable policies and
            prepares an evidence-backed claim for your review.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn btn-primary btn-lg" onClick={startNewClaimNav}>
              <span>Start a claim</span>
              <ArrowRight size={17} aria-hidden="true" />
            </button>
            {health.status === 'connected' && health.services_ready && !health.demo_mode ? (
              <button
                type="button"
                className="btn btn-ghost-dark btn-lg"
                onClick={handleTrySampleLive}
                disabled={loading.upload}
              >
                {loading.upload ? 'Extracting sample...' : 'Try sample claim (Live AI)'}
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-ghost-dark btn-lg"
                onClick={() => setActivePage('how-it-works')}
              >
                How the agent works
              </button>
            )}
          </div>
        </div>
        <div className="hero-visual">
          <HeroIllustration />
        </div>
      </section>

      {/* Workflow Overview */}
      <section>
        <h3 className="section-heading">From purchase invoice to submission-ready claim</h3>
        <p className="section-sub">
          One coordinated autonomous agent workflow — not a generic chatbot or receipt tracker.
        </p>
        <div className="steps-grid">
          {FOUR_STEPS.map((s) => (
            <div key={s.num} className="step-card">
              <span className="step-num">{s.num}</span>
              <div className="step-card-title">{s.title}</div>
              <p className="step-card-desc">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Genuine Differentiation */}
      <section>
        <h3 className="section-heading">Why ClaimPilot is an AI agent</h3>
        <p className="section-sub">
          Specialised callable tools, adaptive branching, transparent uncertainty, and traceable official citations.
        </p>
        <div className="form-grid">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            return (
              <div key={cap.title} className="capability-card">
                <span className="capability-icon" aria-hidden="true">
                  <Icon size={20} />
                </span>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 5 }}>{cap.title}</div>
                  <p className="text-muted text-sm" style={{ lineHeight: 1.55 }}>
                    {cap.desc}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
