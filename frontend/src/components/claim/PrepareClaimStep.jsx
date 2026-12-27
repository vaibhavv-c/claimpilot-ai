import { useEffect, useRef, useState } from 'react';
import {
  FileText,
  Mail,
  Copy,
  Check,
  Printer,
  RotateCw,
  ArrowLeft,
  ArrowRight,
  AlertCircle,
  Loader2,
  AlertTriangle,
  Download,
  ExternalLink,
  ShieldQuestion,
} from 'lucide-react';
import { useClaim } from '../../context/ClaimContext';
import { IssueTextarea } from '../common/IssueTextarea';
import { api } from '../../services/api';
import { buildGmailComposeUrl, buildMailtoLaunch, downloadEmlDraft } from '../../utils/emailUtils';
import { copyToClipboard, formatReportAsText, isSafeExternalUrl } from '../../utils/formatters';

const EMAIL_PURPOSES = [
  { value: 'warranty_claim', label: 'Warranty Claim Request' },
  { value: 'warranty_clarification', label: 'Warranty Terms Clarification' },
  { value: 'inspection_request', label: 'Authorised Inspection Request' },
  { value: 'rejection_followup', label: 'Rejection Clarification Follow-Up' },
];

const TAB_IDS = ['report', 'email', 'rejection'];

export function PrepareClaimStep() {
  const {
    assessment,
    report,
    fetchReport,
    emailDraft,
    setEmailDraft,
    generateEmailDraft,
    rejectionResult,
    runRejectionAssist,
    loading,
    error,
    setStep,
  } = useClaim();

  const [activeTab, setActiveTab] = useState('report'); // report | email | rejection
  const [copiedKey, setCopiedKey] = useState(null);
  const [mailtoNotice, setMailtoNotice] = useState('');
  const [issueOverrideText, setIssueOverrideText] = useState('');
  const [rejectionText, setRejectionText] = useState('');
  const [rejectionDate, setRejectionDate] = useState('');
  const [rejReply, setRejReply] = useState({ recipient: '', subject: '', body: '' });
  const [rejNotice, setRejNotice] = useState('');
  const emailSectionRef = useRef(null);
  const rejInFlightRef = useRef(false);

  useEffect(() => {
    if (assessment && !report && !loading.report) {
      fetchReport();
    }
  }, [assessment, report, loading.report, fetchReport]);

  useEffect(() => {
    if (assessment?.issue?.description && !issueOverrideText) {
      setIssueOverrideText(assessment.issue.description);
    }
  }, [assessment?.issue?.description, issueOverrideText]);

  const currentIssueForKey = issueOverrideText.trim() || assessment?.issue?.description || '';
  const currentDraftKey = assessment
    ? `${assessment.claim_reference}|${assessment.assessment_date}|${currentIssueForKey}|${emailDraft.purpose}`
    : null;
  const isDraftValidForCurrentClaim =
    Boolean(emailDraft.generated) &&
    Boolean(emailDraft.based_on_key) &&
    emailDraft.based_on_key === currentDraftKey;
  const isDraftOutdated =
    Boolean(emailDraft.generated) &&
    Boolean(emailDraft.based_on_key) &&
    emailDraft.based_on_key !== currentDraftKey;

  const handleCopy = async (key, text) => {
    try {
      await copyToClipboard(text);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(null), 2200);
    } catch {
      // ignore
    }
  };

  const handleGenerateEmail = async ({ allowCautiousDraft = false, issueOverride = null } = {}) => {
    if (loading.email) return;
    setMailtoNotice('');
    await generateEmailDraft({
      purpose: emailDraft.purpose,
      recipient: emailDraft.recipient,
      issueOverride: issueOverride !== null ? issueOverride : (issueOverrideText.trim() || null),
      allowCautiousDraft,
    });
  };

  const handleReportCtaClick = async () => {
    setActiveTab('email');
    window.setTimeout(() => {
      emailSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 60);
    if (isDraftValidForCurrentClaim || loading.email) return;
    await handleGenerateEmail();
  };

  const handleTabKeyDown = (e, idx) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      setActiveTab(TAB_IDS[(idx + 1) % TAB_IDS.length]);
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setActiveTab(TAB_IDS[(idx - 1 + TAB_IDS.length) % TAB_IDS.length]);
    }
  };

  const handleRejectionSubmit = async (e) => {
    e?.preventDefault();
    if (rejInFlightRef.current || loading.rejection || rejectionText.trim().length < 10) return;
    rejInFlightRef.current = true;
    setRejNotice('');
    try {
      const res = await runRejectionAssist({
        rejectionReason: rejectionText.trim(),
        manufacturerResponseDate: rejectionDate || null,
      });
      if (res) {
        setRejReply({
          recipient: emailDraft.recipient || '',
          subject: res.followup_email_subject || '',
          body: res.followup_email_body || '',
        });
      }
    } finally {
      rejInFlightRef.current = false;
    }
  };

  if (!assessment) {
    return (
      <div className="card stack-md">
        <p className="text-muted">Complete the warranty assessment before preparing claim documents.</p>
        <div>
          <button type="button" className="btn btn-primary" onClick={() => setStep(3)}>
            Go to Describe Issue
          </button>
        </div>
      </div>
    );
  }

  const validation = emailDraft.issue_validation;

  return (
    <div className="stack-md">
      {/* Horizontal Navigation Tabs (preserved per requirement) */}
      <div className="no-print" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div className="tabs" role="tablist" aria-label="Claim document sections">
          <button
            type="button"
            role="tab"
            id="tab-report"
            aria-selected={activeTab === 'report'}
            aria-controls="panel-report"
            className={`tab-btn ${activeTab === 'report' ? 'active' : ''}`}
            onClick={() => setActiveTab('report')}
            onKeyDown={(e) => handleTabKeyDown(e, 0)}
          >
            <FileText size={14} style={{ marginRight: 6, verticalAlign: -2 }} aria-hidden="true" />
            Claim Report
          </button>
          <button
            type="button"
            role="tab"
            id="tab-email"
            aria-selected={activeTab === 'email'}
            aria-controls="panel-email"
            className={`tab-btn ${activeTab === 'email' ? 'active' : ''}`}
            onClick={() => setActiveTab('email')}
            onKeyDown={(e) => handleTabKeyDown(e, 1)}
          >
            <Mail size={14} style={{ marginRight: 6, verticalAlign: -2 }} aria-hidden="true" />
            Email Draft
          </button>
          <button
            type="button"
            role="tab"
            id="tab-rejection"
            aria-selected={activeTab === 'rejection'}
            aria-controls="panel-rejection"
            className={`tab-btn ${activeTab === 'rejection' ? 'active' : ''}`}
            onClick={() => setActiveTab('rejection')}
            onKeyDown={(e) => handleTabKeyDown(e, 2)}
          >
            <ShieldQuestion size={14} style={{ marginRight: 6, verticalAlign: -2 }} aria-hidden="true" />
            Rejection Assist
          </button>
        </div>

        <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep(5)}>
          <ArrowLeft size={15} aria-hidden="true" />
          <span>Back to Assessment</span>
        </button>
      </div>

      {/* CLAIM REPORT TAB — Dynamic Theme-Aware Preview + Independent White-Page PDF Export */}
      {activeTab === 'report' && (
        <div id="panel-report" role="tabpanel" aria-labelledby="tab-report" className="stack-md">
          {error?.scope === 'report' && (
            <div className="alert alert-error no-print" role="alert">
              <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
              <div className="alert-content">
                {error.message}{' '}
                <button type="button" className="btn btn-secondary btn-sm" style={{ marginLeft: 8 }} onClick={fetchReport}>
                  Retry
                </button>
              </div>
            </div>
          )}

          {loading.report && !report ? (
            <div className="card loading-card">
              <div className="spinner" aria-hidden="true" />
              <p className="text-muted">Preparing structured claim report...</p>
            </div>
          ) : report ? (
            <>
              <div className="no-print" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <span className="text-muted text-sm">
                  Preview adapts to your theme. Downloaded PDF always uses a clean, print-friendly white A4 layout.
                </span>
                <div className="inline-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleCopy('report', formatReportAsText(report))}
                  >
                    {copiedKey === 'report' ? <Check size={15} color="var(--success)" /> : <Copy size={15} />}
                    <span>{copiedKey === 'report' ? 'Report Copied' : 'Copy Text'}</span>
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => window.print()}>
                    <Printer size={15} aria-hidden="true" />
                    <span>Print View</span>
                  </button>
                  <a href={api.getReportPdfUrl(assessment.claim_id)} className="btn btn-primary btn-sm" download>
                    <Download size={15} aria-hidden="true" />
                    <span>Download PDF</span>
                  </a>
                </div>
              </div>

              <article className="report-doc" aria-label="Warranty claim report preview">
                <div className="report-header">
                  <div>
                    <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--report-muted)' }}>
                      ClaimPilot AI · Warranty Claim Assessment Report
                    </div>
                    <h2 style={{ fontSize: 22, fontWeight: 800, marginTop: 4, color: 'var(--report-ink)' }}>
                      {report.product_details?.product_name || 'Product Warranty Claim'}
                    </h2>
                    {report.is_demo && <span className="badge badge-warning mt-2">DEMO MODE — Synthetic Fixture</span>}
                    {!report.is_demo && report.is_synthetic_sample && (
                      <span className="badge badge-neutral mt-2">Synthetic Sample Input · Live AI Investigation</span>
                    )}
                  </div>
                  <div style={{ textAlign: 'right', fontSize: 13, color: 'var(--report-ink)' }}>
                    <div><strong>Reference:</strong> <span className="font-mono">{report.claim_reference}</span></div>
                    <div><strong>Generated:</strong> {report.report_generated_date}</div>
                  </div>
                </div>

                <div className="report-section">
                  <h3>A. Product and Purchase Information</h3>
                  <div className="kv-grid">
                    <div className="kv-item"><strong>Product Name</strong>{report.product_details?.product_name || 'Not confirmed'}</div>
                    <div className="kv-item"><strong>Brand / Manufacturer</strong>{report.product_details?.manufacturer || report.product_details?.brand || 'Not confirmed'}</div>
                    <div className="kv-item"><strong>Model Number</strong>{report.product_details?.model_number || 'Not confirmed'}</div>
                    <div className="kv-item"><strong>Serial / IMEI</strong>{report.product_details?.serial_number || 'Not provided'}</div>
                    <div className="kv-item"><strong>Purchase Date</strong>{report.purchase_information?.purchase_date || 'Not confirmed'}</div>
                    <div className="kv-item">
                      <strong>Purchase Price</strong>
                      {report.purchase_information?.purchase_price != null
                        ? `${report.purchase_information.currency ? report.purchase_information.currency + ' ' : ''}${report.purchase_information.purchase_price}`
                        : 'Not confirmed'}
                    </div>
                    <div className="kv-item"><strong>Seller</strong>{report.purchase_information?.seller_name || 'Not confirmed'}</div>
                    <div className="kv-item"><strong>Invoice Reference</strong>{report.invoice_information?.invoice_number || 'Not confirmed'}</div>
                  </div>
                </div>

                <div className="report-section">
                  <h3>B. Reported Issue (Customer-Reported)</h3>
                  <p style={{ fontSize: 14, marginBottom: 8 }}>{report.reported_issue?.description}</p>
                  <p style={{ fontSize: 12.5, color: 'var(--report-muted)' }}>
                    Onset: {report.reported_issue?.issue_start_date || 'Not specified'} · Physical damage (user-reported): {report.reported_issue?.physical_damage} · Liquid damage (user-reported): {report.reported_issue?.liquid_damage}
                  </p>
                </div>

                <div className="report-section">
                  <h3>C. Warranty Status</h3>
                  <div className="kv-grid">
                    <div className="kv-item"><strong>Warranty Status</strong>{report.warranty_validity?.status}{report.warranty_validity?.is_provisional ? ' (Provisional)' : ''}</div>
                    <div className="kv-item"><strong>Duration</strong>{report.warranty_validity?.duration_label || 'Not verified'}</div>
                    <div className="kv-item"><strong>Start Date</strong>{report.warranty_validity?.start_date || 'Unknown'}</div>
                    <div className="kv-item"><strong>Expiry Date</strong>{report.warranty_validity?.end_date || 'Unknown'}</div>
                  </div>
                </div>

                <div className="report-section">
                  <h3>D. Preliminary Assessment</h3>
                  <p style={{ fontSize: 14, fontWeight: 600, marginBottom: 6 }}>
                    {String(report.preliminary_eligibility?.status || '').replaceAll('_', ' ')}
                  </p>
                  <p style={{ fontSize: 14, marginBottom: 6 }}>{report.preliminary_eligibility?.summary}</p>
                  <p style={{ fontSize: 13, lineHeight: 1.6, color: 'var(--report-muted)' }}>{report.preliminary_eligibility?.reasoning}</p>
                </div>

                <div className="report-section">
                  <h3>E. Key Evidence and Citations</h3>
                  {report.source_urls?.length > 0 ? (
                    <ul style={{ paddingLeft: 18, fontSize: 13, marginTop: 6, display: 'flex', flexDirection: 'column', gap: 5 }}>
                      {report.source_urls.map((s) => (
                        <li key={s.source_id}>
                          <strong>[{s.citation_index}] {s.title}</strong> ({s.verification_status}) —{' '}
                          {isSafeExternalUrl(s.url) ? (
                            <a href={s.url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'underline', color: 'var(--accent-secondary-text)' }}>{s.url}</a>
                          ) : s.url}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p style={{ fontSize: 13, color: 'var(--report-muted)' }}>No external policy URLs were retrieved for this report.</p>
                  )}
                </div>

                <div className="report-section">
                  <h3>F. Recommended Next Actions</h3>
                  <ol style={{ paddingLeft: 20, fontSize: 13.5, display: 'flex', flexDirection: 'column', gap: 5 }}>
                    {(report.recommended_next_steps || []).map((st, idx) => <li key={idx}>{st}</li>)}
                  </ol>
                </div>

                <div className="alert alert-info">
                  <AlertTriangle size={16} className="alert-icon" aria-hidden="true" />
                  <div className="alert-content text-sm"><strong>G. Important Limitations:</strong> {report.disclaimer}</div>
                </div>
              </article>

              {/* Compact CTA Section Directly Below Claim Report Preview */}
              <div className="report-cta-bar no-print">
                <div style={{ minWidth: 220, flex: 1 }}>
                  <div style={{ fontWeight: 700, fontSize: '0.98rem' }}>Ready to contact warranty support?</div>
                  <div className="text-muted text-sm" style={{ marginTop: 2 }}>
                    Prepare a professional email using the product details, assessment and evidence from your warranty report.
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={loading.email}
                  onClick={handleReportCtaClick}
                >
                  {loading.email ? (
                    <>
                      <Loader2 size={15} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />
                      <span>Preparing Draft...</span>
                    </>
                  ) : (
                    <>
                      <Mail size={15} aria-hidden="true" />
                      <span>
                        {isDraftValidForCurrentClaim
                          ? 'View Email Draft'
                          : isDraftOutdated
                            ? 'Regenerate Email Draft'
                            : 'Generate Email Draft'}
                      </span>
                      <ArrowRight size={15} aria-hidden="true" />
                    </>
                  )}
                </button>
              </div>
            </>
          ) : null}
        </div>
      )}

      {/* EMAIL DRAFT TAB */}
      {activeTab === 'email' && (
        <div id="panel-email" role="tabpanel" aria-labelledby="tab-email" ref={emailSectionRef} className="card stack-md">
          <div>
            <div className="inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <h2 className="card-title">Claim email draft generator</h2>
              {emailDraft.is_cautious_draft && emailDraft.generated && (
                <span className="badge badge-warning">Cautious Preliminary Draft</span>
              )}
              {isDraftOutdated && (
                <span className="badge badge-warning">Outdated — details changed</span>
              )}
            </div>
            <p className="card-subtitle">
              Generate a polite, factual email grounded in your report. Reported symptoms are kept distinct from verified invoice and policy facts.
            </p>
          </div>

          <div className="alert alert-info">
            <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
            <div className="alert-content">
              <strong>ClaimPilot prepares your email draft. You remain responsible for reviewing and sending it.</strong>
            </div>
          </div>

          {error?.scope === 'email' && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
              <div className="alert-content">{error.message}</div>
            </div>
          )}

          <div className="form-grid">
            <label className="field">
              <span className="field-label">Email purpose</span>
              <select
                className="select"
                value={emailDraft.purpose}
                onChange={(e) => setEmailDraft((prev) => ({ ...prev, purpose: e.target.value }))}
              >
                {EMAIL_PURPOSES.map((p) => (
                  <option key={p.value} value={p.value}>{p.label}</option>
                ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Recipient email (optional)</span>
              <input
                type="email"
                className="input"
                value={emailDraft.recipient}
                onChange={(e) => setEmailDraft((prev) => ({ ...prev, recipient: e.target.value }))}
                placeholder="Paste verified official support email"
              />
            </label>
          </div>

          <div className="field">
            <label htmlFor="email-issue-override" className="field-label">Reported issue description (editable)</label>
            <IssueTextarea
              id="email-issue-override"
              value={issueOverrideText}
              onChange={(e) => setIssueOverrideText(e.target.value)}
              placeholder="Describe what happens when you use the product (e.g., Screen stopped responding to touch after a normal restart.)"
              rows={3}
              maxLength={2000}
            />
          </div>

          {/* Intelligent Clarification Panel when description is empty, gibberish, irrelevant, or vague */}
          {emailDraft.clarification_required && validation && (
            <div className="card-subtle stack-sm" style={{ borderColor: 'var(--warning-border)', background: 'var(--warning-bg)' }} role="status">
              <div className="inline-actions" style={{ gap: 8 }}>
                <AlertTriangle size={17} color="var(--warning-text)" aria-hidden="true" />
                <strong style={{ color: 'var(--warning-text)' }}>Clarification needed before drafting a claim email</strong>
              </div>
              <p className="text-sm" style={{ color: 'var(--text)' }}>
                {validation.clarification_message}
              </p>

              {validation.clarification_questions?.length > 0 && (
                <div>
                  <div className="text-sm" style={{ fontWeight: 600, marginBottom: 4 }}>Helpful questions to answer:</div>
                  <ul className="text-sm" style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 3 }}>
                    {validation.clarification_questions.map((q, idx) => <li key={idx}>{q}</li>)}
                  </ul>
                </div>
              )}

              {validation.examples?.length > 0 && (
                <div className="stack-sm" style={{ gap: 6 }}>
                  <div className="text-sm text-muted" style={{ fontWeight: 600 }}>Examples (click to use as a starting point):</div>
                  <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 6 }}>
                    {validation.examples.map((ex, idx) => (
                      <button
                        key={idx}
                        type="button"
                        className="btn btn-secondary btn-sm"
                        style={{ fontWeight: 500, whiteSpace: 'normal', textAlign: 'left' }}
                        onClick={() => setIssueOverrideText(ex)}
                      >
                        “{ex}”
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="inline-actions" style={{ marginTop: 4 }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={loading.email}
                  onClick={() => handleGenerateEmail({ issueOverride: issueOverrideText })}
                >
                  Update Issue &amp; Generate Email
                </button>
                {validation.cautious_draft_allowed && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={loading.email}
                    onClick={() => handleGenerateEmail({ allowCautiousDraft: true, issueOverride: issueOverrideText })}
                  >
                    Continue with Cautious Draft
                  </button>
                )}
              </div>
            </div>
          )}

          <div className="inline-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => handleGenerateEmail()}
              disabled={loading.email}
            >
              {loading.email ? (
                <>
                  <Loader2 size={16} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />
                  <span>Generating Draft...</span>
                </>
              ) : (
                <>
                  <RotateCw size={15} aria-hidden="true" />
                  <span>{emailDraft.generated ? 'Regenerate Draft' : 'Generate Email Draft'}</span>
                </>
              )}
            </button>
            {emailDraft.generated && (
              <>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    const launch = buildMailtoLaunch({
                      recipient: emailDraft.recipient,
                      subject: emailDraft.subject,
                      body: emailDraft.body,
                    });
                    if (!launch.recipientValid) {
                      setMailtoNotice('The recipient email format looks invalid. Clear or fix it before opening your mail client.');
                      return;
                    }
                    if (launch.isTooLong) {
                      setMailtoNotice('This draft is too long for a mailto link, so only the recipient and subject were pre-filled. Use Copy Email, Download .eml Draft, or Gmail Compose.');
                    } else {
                      setMailtoNotice('Opening your default mail app. Remember to manually attach your downloaded Warranty Claim Report PDF before sending.');
                    }
                    window.location.href = launch.url;
                  }}
                >
                  <Mail size={15} aria-hidden="true" />
                  <span>Open Mail Client</span>
                </button>
                <a
                  href={buildGmailComposeUrl({
                    recipient: emailDraft.recipient,
                    subject: emailDraft.subject,
                    body: emailDraft.body,
                  })}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary"
                >
                  <ExternalLink size={15} aria-hidden="true" />
                  <span>Open Gmail Compose</span>
                </a>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() =>
                    downloadEmlDraft({
                      recipient: emailDraft.recipient,
                      subject: emailDraft.subject,
                      body: emailDraft.body,
                      filename: `Claim_Email_${assessment.claim_reference || 'draft'}.eml`,
                    })
                  }
                >
                  <Download size={15} aria-hidden="true" />
                  <span>Download .eml Draft</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => handleCopy('full-email', `Subject: ${emailDraft.subject}\n\n${emailDraft.body}`)}
                >
                  {copiedKey === 'full-email' ? <Check size={15} color="var(--success)" /> : <Copy size={15} />}
                  <span>{copiedKey === 'full-email' ? 'Copied Full Email' : 'Copy Email'}</span>
                </button>
              </>
            )}
          </div>

          {mailtoNotice && (
            <div className="alert alert-info" role="status">
              <AlertTriangle size={16} className="alert-icon" aria-hidden="true" />
              <div className="alert-content text-sm">{mailtoNotice}</div>
            </div>
          )}

          {emailDraft.generated && (
            <>
              {emailDraft.recipient && (
                <div className="inline-actions" style={{ justifyContent: 'space-between', padding: '10px 12px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', background: 'var(--surface-subtle)' }}>
                  <span className="text-sm"><strong>Recipient:</strong> {emailDraft.recipient}</span>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('recipient', emailDraft.recipient)}>
                    {copiedKey === 'recipient' ? <Check size={14} color="var(--success)" /> : <Copy size={14} />}
                    <span>{copiedKey === 'recipient' ? 'Copied' : 'Copy Recipient'}</span>
                  </button>
                </div>
              )}
              <div className="text-sm text-muted">
                Note: Browser mail links cannot attach files automatically. Please manually attach your downloaded Warranty Claim Report PDF (and invoice/photos) before sending.
              </div>
              <label className="field">
                <span className="field-label">
                  <span>Subject</span>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('subject', emailDraft.subject)}>
                    {copiedKey === 'subject' ? <Check size={14} color="var(--success)" /> : <Copy size={14} />}
                    <span>{copiedKey === 'subject' ? 'Copied' : 'Copy Subject'}</span>
                  </button>
                </span>
                <input
                  type="text"
                  className="input"
                  value={emailDraft.subject}
                  onChange={(e) => setEmailDraft((prev) => ({ ...prev, subject: e.target.value }))}
                />
              </label>

              <label className="field">
                <span className="field-label">
                  <span>Email body</span>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('body', emailDraft.body)}>
                    {copiedKey === 'body' ? <Check size={14} color="var(--success)" /> : <Copy size={14} />}
                    <span>{copiedKey === 'body' ? 'Email Copied' : 'Copy Body'}</span>
                  </button>
                </span>
                <textarea
                  className="textarea font-mono"
                  style={{ minHeight: 320, fontSize: 13, lineHeight: 1.6 }}
                  value={emailDraft.body}
                  onChange={(e) => setEmailDraft((prev) => ({ ...prev, body: e.target.value }))}
                />
              </label>

              {emailDraft.warnings?.length > 0 && (
                <div className="card-subtle">
                  <strong className="text-sm">Before sending:</strong>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: 13, color: 'var(--text-secondary)' }}>
                    {emailDraft.warnings.map((w, idx) => <li key={idx}>{w}</li>)}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* REJECTION ASSISTANCE TAB */}
      {activeTab === 'rejection' && (
        <div id="panel-rejection" role="tabpanel" aria-labelledby="tab-rejection" className="card stack-md">
          <div>
            <h2 className="card-title">Rejection Assist — Response Analysis</h2>
            <p className="card-subtitle">
              Paste the rejection or support response you received so we can compare it with your claim and prepare a follow-up reply.
            </p>
          </div>

          <form className="stack-md" onSubmit={handleRejectionSubmit}>
            <div className="field">
              <label htmlFor="prep-rej-input" className="field-label">Paste the manufacturer&apos;s response</label>
              <IssueTextarea
                id="prep-rej-input"
                value={rejectionText}
                onChange={(e) => setRejectionText(e.target.value)}
                placeholder="Paste the exact reason from your service job sheet or rejection email..."
                rows={5}
                maxLength={3000}
                required
                disabled={loading.rejection}
              />
            </div>
            <label className="field" style={{ maxWidth: 260 }}>
              <span className="field-label">Response date (optional)</span>
              <input
                type="date"
                className="input"
                value={rejectionDate}
                onChange={(e) => setRejectionDate(e.target.value)}
                disabled={loading.rejection}
              />
            </label>
            {error?.scope === 'rejection' && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
                <div className="alert-content">{error.message}</div>
              </div>
            )}
            <div className="inline-actions">
              <button type="submit" className="btn btn-primary" disabled={loading.rejection || rejectionText.trim().length < 10}>
                {loading.rejection ? (
                  <>
                    <Loader2 size={15} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />
                    <span>Analysing the manufacturer&apos;s response...</span>
                  </>
                ) : (
                  'Generate Reply'
                )}
              </button>
              {rejectionText && (
                <button type="button" className="btn btn-secondary" disabled={loading.rejection} onClick={() => setRejectionText('')}>
                  Clear
                </button>
              )}
            </div>
          </form>

          {rejectionResult && (() => {
            const effRecipient = rejReply.recipient;
            const effSubject = rejReply.subject || rejectionResult.followup_email_subject || '';
            const effBody = rejReply.body || rejectionResult.followup_email_body || '';
            return (
              <div className="stack-md mt-2">
                <div className="card-subtle">
                  <strong className="text-sm">Analysis summary</strong>
                  <p className="text-sm mt-2">{rejectionResult.summary}</p>
                  <strong className="text-sm mt-3" style={{ display: 'block' }}>Comparison against retrieved policy evidence</strong>
                  <p className="text-muted text-sm mt-2">{rejectionResult.policy_comparison}</p>
                </div>

                <div className="workspace-grid">
                  <div className="card-subtle">
                    <strong className="text-sm">Missing / helpful evidence</strong>
                    <ul className="text-sm text-muted mt-2" style={{ paddingLeft: 18 }}>
                      {rejectionResult.missing_evidence.map((m, i) => <li key={i}>{m}</li>)}
                    </ul>
                  </div>
                  <div className="card-subtle">
                    <strong className="text-sm">Clarification questions to ask</strong>
                    <ul className="text-sm text-muted mt-2" style={{ paddingLeft: 18 }}>
                      {rejectionResult.clarification_questions.map((q, i) => <li key={i}>{q}</li>)}
                    </ul>
                  </div>
                </div>

                <div className="card-subtle stack-sm">
                  <strong className="text-sm">Editable follow-up reply</strong>
                  <label className="field">
                    <span className="field-label">Recipient (optional — enter verified support email)</span>
                    <input type="email" className="input" value={effRecipient} onChange={(e) => setRejReply((p) => ({ ...p, recipient: e.target.value, subject: effSubject, body: effBody }))} placeholder="Paste official support email address" />
                  </label>
                  <label className="field">
                    <span className="field-label">Subject</span>
                    <input type="text" className="input" value={effSubject} onChange={(e) => setRejReply((p) => ({ ...p, subject: e.target.value, body: effBody }))} />
                  </label>
                  <label className="field">
                    <span className="field-label">Reply body</span>
                    <textarea className="textarea font-mono" style={{ minHeight: 200, fontSize: 13 }} value={effBody} onChange={(e) => setRejReply((p) => ({ ...p, subject: effSubject, body: e.target.value }))} />
                  </label>
                  <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8 }}>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('rej-email', effBody)}>
                      {copiedKey === 'rej-email' ? <Check size={14} color="var(--success)" /> : <Copy size={14} />}
                      <span>{copiedKey === 'rej-email' ? 'Reply Copied' : 'Copy Reply'}</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => {
                        const launch = buildMailtoLaunch({ recipient: effRecipient, subject: effSubject, body: effBody });
                        if (!launch.recipientValid) {
                          setRejNotice('Invalid recipient email format. Fix or clear it first.');
                          return;
                        }
                        if (launch.isTooLong) {
                          setRejNotice('Reply is too long for a mailto link. Only recipient and subject were pre-filled — please use Copy Reply.');
                        } else {
                          setRejNotice('Opening your default email client. Review carefully before sending.');
                        }
                        window.location.href = launch.url;
                      }}
                    >
                      <Mail size={14} aria-hidden="true" />
                      <span>Compose Email</span>
                    </button>
                    <button type="button" className="btn btn-secondary btn-sm" disabled={loading.rejection || rejectionText.trim().length < 10} onClick={handleRejectionSubmit}>
                      <RotateCw size={14} aria-hidden="true" />
                      <span>Regenerate Reply</span>
                    </button>
                  </div>
                  {rejNotice && <div className="alert alert-info text-sm" role="status">{rejNotice}</div>}
                </div>

                <div className="alert alert-warning">
                  <AlertTriangle size={16} className="alert-icon" aria-hidden="true" />
                  <div className="alert-content text-sm">{rejectionResult.disclaimer}</div>
                </div>
              </div>
            );
          })()}
        </div>
      )}
    </div>
  );
}
