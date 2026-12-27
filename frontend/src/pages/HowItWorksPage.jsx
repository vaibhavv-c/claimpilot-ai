import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { VerticalRoadmap } from '../components/landing/VerticalRoadmap';
import { useDocumentMeta } from '../hooks/useDocumentMeta';

export function HowItWorksPage() {
  useDocumentMeta({
    title: 'How It Works',
    description: 'Explore the 6-step autonomous warranty investigation workflow in ClaimPilot AI.',
  });

  return (
    <section className="lp-section">
      <div className="lp-inner">
        <div className="lp-section-head">
          <div className="lp-eyebrow">How it works</div>
          <h1 className="lp-h1" style={{ fontSize: 'var(--text-section)' }}>
            Six steps from invoice to claim package.
          </h1>
          <p className="lp-lead">
            Scroll through the alternating workflow or click any stage to expand details.
          </p>
        </div>

        <VerticalRoadmap />

        <div className="card mt-3" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 14, marginTop: 48 }}>
          <div>
            <h2 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Ready to try ClaimPilot AI?</h2>
            <p className="text-muted text-sm">Launch an account or test immediately as a guest.</p>
          </div>
          <div className="inline-actions">
            <Link to="/guest" className="btn btn-secondary btn-sm">Guest Demo</Link>
            <Link to="/register" className="btn btn-primary btn-sm">
              <span>Start a Claim</span>
              <ArrowRight size={15} />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
