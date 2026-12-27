import { Lock, AlertTriangle, FileType, Info, Server } from 'lucide-react';
import { useClaim } from '../context/ClaimContext';

export function HelpLimitationsPage() {
  const { health } = useClaim();

  return (
    <div className="stack-lg">
      <div className="card">
        <h2 style={{ fontSize: 22, fontWeight: 800, letterSpacing: '-0.02em', marginBottom: 8 }}>
          Help, Privacy &amp; Important Limitations
        </h2>
        <p className="text-muted" style={{ maxWidth: 740 }}>
          ClaimPilot AI is an educational, hackathon-ready MVP built to help Indian consumers organise warranty
          evidence honestly. Please review these limitations before relying on any assessment.
        </p>
      </div>

      <div className="workspace-grid">
        <div className="card stack-sm">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <AlertTriangle size={18} color="#D97706" aria-hidden="true" />
            <h3 className="card-title">Not a Warranty Guarantee or Legal Advice</h3>
          </div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            Assessments are strictly preliminary and evidence-based. Final claim eligibility is always decided by
            the manufacturer, authorised service centre, or warranty provider after verifying original documents
            and inspecting the product.
          </p>
        </div>

        <div className="card stack-sm">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Lock size={18} color="#16834B" aria-hidden="true" />
            <h3 className="card-title">Privacy &amp; Data Handling</h3>
          </div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            Uploaded invoices are validated in memory, processed by the configured external AI service (Gemini)
            for extraction, and not stored persistently on disk. Personal identifiers like invoice numbers and
            seller names are never sent to Tavily warranty search. Avoid uploading unnecessary sensitive data.
          </p>
        </div>

        <div className="card stack-sm">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <FileType size={18} color="#161815" aria-hidden="true" />
            <h3 className="card-title">Supported Invoice Formats</h3>
          </div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            PDF, JPG, JPEG, and PNG files up to 10 MB (one invoice per claim). Encrypted/password-protected PDFs,
            corrupted images, and excessively large image dimensions are rejected for security.
          </p>
        </div>

        <div className="card stack-sm">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Info size={18} color="#2563EB" aria-hidden="true" />
            <h3 className="card-title">Research &amp; Historical Policy Limits</h3>
          </div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            Manufacturer policies retrieved from the web reflect current pages and snippets — they may differ from
            terms in effect on your original purchase date. Search snippets are not complete legal policy
            documents.
          </p>
        </div>
      </div>

      <div className="card stack-sm">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Server size={18} color="#161815" aria-hidden="true" />
          <h3 className="card-title">Local Backend Configuration Status</h3>
        </div>
        <p className="text-sm text-muted">
          Status: <strong>{health.status === 'connected' ? 'Connected' : 'Disconnected'}</strong> ·{' '}
          Gemini configured: <strong>{health.gemini_configured ? 'Yes' : 'No'}</strong> ·{' '}
          Tavily configured: <strong>{health.tavily_configured ? 'Yes' : 'No'}</strong> ·{' '}
          Demo mode: <strong>{health.demo_mode ? 'Enabled' : 'Disabled'}</strong>
        </p>
        <p className="text-sm text-muted">
          To enable live extraction and research, add <code>GEMINI_API_KEY</code> and{' '}
          <code>TAVILY_API_KEY</code> to <code>backend/.env</code> and restart Uvicorn. Keep{' '}
          <code>DEMO_MODE=true</code> only for synthetic hackathon walkthroughs.
        </p>
      </div>
    </div>
  );
}
