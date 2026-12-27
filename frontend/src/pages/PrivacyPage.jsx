import { AlertTriangle, Database, FileText, Lock, Server, ShieldCheck } from 'lucide-react';
import { useDocumentMeta } from '../hooks/useDocumentMeta';

export function PrivacyPage() {
  useDocumentMeta({
    title: 'Privacy Policy & Terms',
    description: 'How ClaimPilot AI collects, uses, processes, and stores your information and your privacy controls.',
  });

  return (
    <section className="lp-section">
      <div className="lp-inner stack-lg" style={{ maxWidth: 920 }}>
        <header>
          <div className="lp-eyebrow">Privacy Policy</div>
          <h1 className="lp-h1" style={{ fontSize: 'var(--text-section)', marginBottom: 12 }}>
            Privacy, Storage &amp; Terms
          </h1>
          <p className="lp-lead">
            A clear, plain-language explanation of what information ClaimPilot AI collects, how documents are processed,
            how data is shared with service providers, and the privacy controls available to you.
          </p>
        </header>

        <article className="card stack-md" style={{ padding: 'clamp(1.5rem, 3vw, 2.25rem)' }}>
          <div className="inline-actions" style={{ gap: 10 }}>
            <Database size={20} color="var(--text)" aria-hidden="true" />
            <h2 style={{ fontSize: 'var(--text-h3)', fontWeight: 700 }}>Storage and Retention</h2>
          </div>

          <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
            ClaimPilot AI separates registered user accounts from temporary guest sessions. The sections below explain
            what is stored and how long it is kept.
          </p>

          <div className="stack-md" style={{ borderTop: '1px solid var(--border)', paddingTop: 18 }}>
            <section className="stack-sm" style={{ gap: 6 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Information we collect &amp; why</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                For registered accounts, we store your name, email address, optional contact number, country, display and
                notification preferences, hashed password, active session records, registered product details, uploaded
                documents, claim drafts, investigation results, source references, and warranty reminders. This lets you
                manage products, review claim history, and reuse saved invoices across future claims.
              </p>
            </section>

            <section className="stack-sm" style={{ gap: 6, borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Uploaded invoices &amp; document processing</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                Documents uploaded to your account Vault or Product Passport are validated before storage and stored in a
                protected area outside publicly accessible web paths. Image uploads are re-encoded to strip metadata.
                Access requires an authenticated session linked to your account. In guest sessions, uploaded invoice files
                are processed in memory during extraction and are not saved to a permanent account Vault.
              </p>
            </section>

            <section className="stack-sm" style={{ gap: 6, borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Extracted details, claim history &amp; reports</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                Extracted invoice fields (including edits you make), reported issue descriptions, retrieved policy
                references, agent progress summaries, assessment snapshots, and claim status history are kept inside your
                account. Warranty Claim Report PDFs are generated dynamically from the saved claim snapshot when you
                download them.
              </p>
            </section>

            <section className="stack-sm" style={{ gap: 6, borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Temporary guest &amp; cache data</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                Guest sessions remain temporary and expire automatically after inactivity (default: 120 minutes) or when
                the service restarts. General, non-personal manufacturer policy snippets may be cached briefly (default:
                60 minutes) without including customer names, invoice numbers, or seller details.
              </p>
            </section>

            <section className="stack-sm" style={{ gap: 6, borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Retention, export &amp; deletion controls</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                Registered account records do not currently have an automatic expiration period — they remain available
                until you delete individual items (products, documents, or claims) or delete your account in Settings.
                Deleting your account removes associated profile records and triggers removal of unreferenced uploaded
                files. You can export your account data as JSON from Settings at any time.
              </p>
            </section>

            <section className="stack-sm" style={{ gap: 6, borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>Security considerations</h3>
              <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.65 }}>
                We apply industry-standard password hashing, session validation, CSRF protection, and ownership checks on
                protected requests. No system can guarantee absolute security, and uploaded files are not additionally
                encrypted at rest by the application itself. Avoid uploading unnecessary sensitive personal information
                on invoices.
              </p>
            </section>
          </div>
        </article>

        <div className="workspace-grid">
          <div className="card stack-sm">
            <div className="inline-actions"><Lock size={18} color="var(--success)" aria-hidden="true" /><h2 className="card-title">Account Protection</h2></div>
            <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
              Passwords are stored as salted cryptographic hashes. Sessions use secure HttpOnly cookies and CSRF tokens
              on state-changing requests, with strict ownership verification for every protected resource.
            </p>
          </div>
          <div className="card stack-sm">
            <div className="inline-actions"><Server size={18} color="var(--text)" aria-hidden="true" /><h2 className="card-title">Service Providers &amp; AI Processing</h2></div>
            <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
              Your content is not processed exclusively on your device. Invoice extraction and eligibility reasoning send
              relevant data to Google Gemini, and warranty research sends product-level queries (with invoice numbers,
              prices, and seller names removed) to Tavily Search.
            </p>
          </div>
        </div>

        <div className="card stack-sm">
          <div className="inline-actions"><ShieldCheck size={18} color="var(--text)" aria-hidden="true" /><h2 className="card-title">Responsible AI Boundaries</h2></div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            ClaimPilot AI never guarantees warranty approval, never fabricates citations, and never sends emails
            automatically. Uploaded documents and retrieved webpages are treated as untrusted data to reduce prompt
            injection risks.
          </p>
        </div>

        <div id="terms" className="card stack-sm" style={{ scrollMarginTop: 'calc(var(--navbar-height) + 16px)' }}>
          <div className="inline-actions"><FileText size={18} color="var(--text)" aria-hidden="true" /><h2 className="card-title">Terms &amp; Conditions Summary</h2></div>
          <p className="text-muted text-sm" style={{ lineHeight: 1.6 }}>
            ClaimPilot AI provides preliminary, evidence-based warranty research and claim preparation assistance.
            It does not constitute legal advice or a manufacturer warranty determination. Final eligibility is always
            decided by the manufacturer or authorised service provider following product inspection.
          </p>
        </div>

        <div className="alert alert-info">
          <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content text-sm">
            <strong>Privacy choices:</strong> You remain in control of what you upload, what you edit, and whether you
            send any drafted email. You can review, export, or delete your account information anytime in Settings.
          </div>
        </div>
      </div>
    </section>
  );
}
