import { useEffect, useRef, useState } from 'react';
import {
  ArrowDown,
  FileCheck2,
  Globe,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';

const STEPS = [
  {
    id: 'upload',
    icon: UploadCloud,
    title: 'Upload Invoice',
    desc: 'Upload your PDF, JPG, or PNG purchase invoice once — or load a synthetic sample.',
    detail: 'Magic-byte validation strips unsafe metadata while Gemini extracts product, date, seller, and warranty fields into structured JSON.',
    tag: 'Stage 1',
  },
  {
    id: 'verify',
    icon: ShieldCheck,
    title: 'Verify Details',
    desc: 'Review extracted details, fill missing values, and describe the observable issue.',
    detail: 'You stay in control of every field. Tri-state damage and repair questions avoid unsafe assumptions about unknown history.',
    tag: 'Stage 2',
  },
  {
    id: 'analyse',
    icon: Globe,
    title: 'Analyse Warranty',
    desc: 'The autonomous agent searches official manufacturer policies and checks eligibility.',
    detail: 'Tavily searches India-specific official domains without personal invoice numbers, while deterministic date logic computes your warranty window.',
    tag: 'Stage 3',
  },
  {
    id: 'generate',
    icon: FileCheck2,
    title: 'Generate Claim',
    desc: 'Download your evidence-backed PDF report and customise a ready-to-send email draft.',
    detail: 'Every claim reference, timeline date, exclusion, and citation stays grounded in verified records for your final review.',
    tag: 'Stage 4',
  },
];

export function VerticalRoadmap() {
  const listRef = useRef(null);
  const [fillPct, setFillPct] = useState(25);
  const [expandedId, setExpandedId] = useState('upload');

  useEffect(() => {
    let rafId = 0;
    const updateProgress = () => {
      rafId = 0;
      const el = listRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      const start = vh * 0.72;
      const raw = (start - rect.top) / Math.max(1, rect.height);
      setFillPct(Math.max(0, Math.min(100, Math.round(raw * 100))));
    };
    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(updateProgress);
    };
    updateProgress();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
  }, []);

  return (
    <ol ref={listRef} className="vroadmap" aria-label="ClaimPilot AI 4-stage warranty roadmap">
      <div className="vroadmap-rail" aria-hidden="true">
        <div className="vroadmap-rail-fill" style={{ height: `${fillPct}%` }} />
      </div>

      {STEPS.map((step, idx) => {
        const Icon = step.icon;
        const side = idx % 2 === 0 ? 'left' : 'right';
        const threshold = (idx / Math.max(1, STEPS.length - 1)) * 88;
        const active = fillPct >= threshold || idx === 0;
        const isExpanded = expandedId === step.id;

        return (
          <li key={step.id} className={`vroadmap-item ${side} ${active ? 'active' : ''}`}>
            <div className="vroadmap-node-col">
              <button
                type="button"
                className="vroadmap-node"
                onClick={() => setExpandedId(isExpanded ? null : step.id)}
                aria-expanded={isExpanded}
                aria-label={`${step.tag}: ${step.title}`}
              >
                <Icon size={18} aria-hidden="true" />
              </button>
              {idx < STEPS.length - 1 && (
                <ArrowDown size={15} className="vroadmap-arrow" aria-hidden="true" />
              )}
            </div>

            <div className="vroadmap-card-slot">
              <div
                className="vroadmap-card"
                role="button"
                tabIndex={0}
                onClick={() => setExpandedId(isExpanded ? null : step.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setExpandedId(isExpanded ? null : step.id);
                  }
                }}
                style={{ cursor: 'pointer' }}
              >
                <span className="badge badge-neutral" style={{ marginBottom: 8 }}>{step.tag}</span>
                <h3 style={{ fontSize: '1.08rem', fontWeight: 700, marginBottom: 4 }}>{step.title}</h3>
                <p className="text-muted text-sm">{step.desc}</p>
                {isExpanded && (
                  <p className="text-sm mt-3 fade-in" style={{ color: 'var(--text)', paddingTop: 10, borderTop: '1px solid var(--border-subtle)' }}>
                    {step.detail}
                  </p>
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
