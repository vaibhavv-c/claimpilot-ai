import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useLocation } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  GitBranch,
  Loader2,
  Mail,
  Play,
  RotateCcw,
  ShieldQuestion,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { AgentProgressTrace } from '../components/assessment/AgentProgressTrace';
import { CollapsibleSourceList } from '../components/assessment/CollapsibleSourceList';
import { IssueTextarea } from '../components/common/IssueTextarea';
import { useTheme } from '../context/ThemeContext';
import { api } from '../services/api';
import { buildGmailComposeUrl, buildMailtoLaunch, downloadEmlDraft } from '../utils/emailUtils';
import { copyToClipboard } from '../utils/formatters';
import { detectProductContext } from '../utils/productContext';

const CLAIM_STATUSES = [
  'draft',
  'investigation_in_progress',
  'additional_evidence_required',
  'assessment_completed',
  'claim_package_prepared',
  'submitted_by_user',
  'awaiting_manufacturer_response',
  'accepted',
  'rejected',
  'resolved',
  'archived',
];

export function ClaimDetailPage() {
  const { claimId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { resolved } = useTheme();
  const [claim, setClaim] = useState(null);
  const [agentLive, setAgentLive] = useState(null);
  const [tab, setTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(() => location.state?.investigationStartError || null);
  const [copied, setCopied] = useState('');
  const [mailtoNotice, setMailtoNotice] = useState('');
  const [issueForm, setIssueForm] = useState({
    issue_description: '',
    issue_start_date: '',
    reported_damage: 'unknown',
    liquid_damage: 'unknown',
    previous_repair_details: 'unknown',
    modifications: 'unknown',
    extended_warranty_provider: '',
  });
  const [rejText, setRejText] = useState('');
  const [rejBusy, setRejBusy] = useState(false);
  const [rejStatus, setRejStatus] = useState('');
  const [rejReply, setRejReply] = useState({ recipient: '', subject: '', body: '' });
  const [rejNotice, setRejNotice] = useState('');
  const rejInFlightRef = useRef(false);
  const [emailPurpose, setEmailPurpose] = useState('warranty_claim');
  const [emailRecipient, setEmailRecipient] = useState('');
  const [emailIssueOverride, setEmailIssueOverride] = useState('');
  const [emailClarification, setEmailClarification] = useState(null);
  const [emailBusy, setEmailBusy] = useState(false);
  const emailInFlightRef = useRef(false);
  const pollRef = useRef(null);

  const stopPoll = () => {
    if (pollRef.current) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getPersistentClaim(claimId);
      setClaim(data);
      setIssueForm({
        issue_description: data.issue_description || '',
        issue_start_date: data.issue_start_date || '',
        reported_damage: data.reported_damage || 'unknown',
        liquid_damage: data.liquid_damage || 'unknown',
        previous_repair_details: data.previous_repair_details || 'unknown',
        modifications: data.modifications || 'unknown',
        extended_warranty_provider: data.extended_warranty_provider || '',
      });
      setEmailIssueOverride(data.issue_description || '');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [claimId]);

  useEffect(() => {
    load();
    return () => stopPoll();
  }, [load]);

  const startInvestigation = async (e, { useFallbackModel = false } = {}) => {
    e?.preventDefault();
    if (running) return;
    setError(null);
    if (issueForm.issue_description.trim().length < 10) {
      setError('Describe the product issue in at least 10 characters.');
      return;
    }
    setRunning(true);
    setTab('agent');
    try {
      if (!useFallbackModel) {
        await api.updatePersistentClaim(claimId, issueForm);
      }
      const st = await api.startPersistentInvestigation(claimId, { useFallbackModel });
      setAgentLive(st);
      stopPoll();
      pollRef.current = window.setInterval(async () => {
        try {
          const cur = await api.getAgentStatus(claimId);
          setAgentLive(cur);
          if (cur.run_state === 'completed' || cur.run_state === 'failed' || cur.run_state === 'cancelled') {
            stopPoll();
            setRunning(false);
            await load();
            if (cur.run_state === 'completed') setTab('assessment');
          }
        } catch {
          stopPoll();
          setRunning(false);
        }
      }, 500);
    } catch (err) {
      setError(err.message);
      setRunning(false);
    }
  };

  const handleStatusChange = async (newStatus) => {
    const updated = await api.updatePersistentClaim(claimId, { claim_status: newStatus });
    setClaim(updated);
  };

  const handleToggleAction = async (idx, checked) => {
    const next = { ...(claim.action_plan_state || {}), [String(idx)]: checked };
    const updated = await api.updatePersistentClaim(claimId, { action_plan_state: next });
    setClaim(updated);
  };

  const handleGenerateEmail = async ({ allowCautiousDraft = false, issueOverride = null } = {}) => {
    if (emailInFlightRef.current) return;
    emailInFlightRef.current = true;
    setEmailBusy(true);
    setError(null);
    setMailtoNotice('');
    try {
      const res = await api.generatePersistentEmail(claimId, {
        purpose: emailPurpose,
        recipient: emailRecipient || null,
        issue_override: issueOverride !== null ? issueOverride : (emailIssueOverride.trim() || null),
        allow_cautious_draft: Boolean(allowCautiousDraft),
      });
      if (res?.clarification_required) {
        setEmailClarification(res.issue_validation);
      } else {
        setEmailClarification(null);
        await load();
      }
    } catch (err) {
      setError(err.message);
    } finally {
      emailInFlightRef.current = false;
      setEmailBusy(false);
    }
  };

  const handleSaveEmailEdit = async () => {
    if (!claim?.email_draft) return;
    await api.updatePersistentClaim(claimId, { email_draft: claim.email_draft });
    setCopied('saved');
    setTimeout(() => setCopied(''), 2000);
  };

  const handleRejection = async (e) => {
    e?.preventDefault();
    if (rejInFlightRef.current || rejText.trim().length < 10) return;
    rejInFlightRef.current = true;
    setRejBusy(true);
    setRejNotice('');
    setRejStatus("Analysing the manufacturer's response...");
    setError(null);
    try {
      const res = await api.analyzePersistentRejection(claimId, { rejection_reason: rejText.trim() });
      setRejReply({
        recipient: emailRecipient || '',
        subject: res?.followup_email_subject || '',
        body: res?.followup_email_body || '',
      });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      rejInFlightRef.current = false;
      setRejBusy(false);
      setRejStatus('');
    }
  };

  const handleCopy = async (key, text) => {
    await copyToClipboard(text);
    setCopied(key);
    setTimeout(() => setCopied(''), 2000);
  };

  if (loading) return <div className="card loading-card"><div className="spinner" /></div>;
  if (!claim) return <div className="alert alert-error">{error || 'Claim not found.'}</div>;

  const assess = claim.assessment;
  const emailDraft = claim.email_draft;

  return (
    <div className="stack-md fade-in">
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div className="inline-actions">
            <h2 style={{ fontSize: 21, fontWeight: 800 }}>{claim.product_name}</h2>
            <span className="badge badge-dark font-mono">{claim.claim_reference}</span>
          </div>
          <p className="text-muted text-sm mt-2">
            Warranty: <strong>{claim.warranty_status}</strong> · Assessment: <strong>{claim.preliminary_eligibility.replaceAll('_', ' ')}</strong>
          </p>
        </div>

        <div className="inline-actions">
          <select className="select" style={{ width: 220 }} value={claim.claim_status} onChange={(e) => handleStatusChange(e.target.value)} aria-label="Claim status">
            {CLAIM_STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>)}
          </select>
          {assess && (
            <a href={api.getPersistentClaimPdfUrl(claimId, resolved)} className="btn btn-primary btn-sm" download>
              <Download size={14} /> PDF Report
            </a>
          )}
          <button
            type="button"
            className="btn btn-danger-outline btn-sm"
            onClick={async () => {
              if (!window.confirm('Delete this claim permanently?')) return;
              await api.deletePersistentClaim(claimId);
              navigate('/claims');
            }}
          >
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error"><AlertCircle size={18} className="alert-icon" /><div>{error}</div></div>}

      <div className="tabs">
        {[
          { id: 'overview', label: 'Issue & Run' },
          { id: 'agent', label: 'Agent Activity' },
          { id: 'assessment', label: 'Assessment & Sources' },
          { id: 'documents', label: 'Email & PDF' },
          { id: 'rejection', label: 'Rejection Assist' },
          { id: 'timeline', label: 'History' },
        ].map((t) => (
          <button key={t.id} type="button" className={`tab-btn ${tab === t.id ? 'active' : ''}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (() => {
        const snap = claim.product_snapshot || {};
        const pCtx = detectProductContext({
          productName: claim.product_name || snap.product_name || '',
          category: snap.product_category || snap.category || '',
          notes: snap.warranty_information || '',
        });
        return (
          <form className="card stack-md" onSubmit={startInvestigation}>
            {pCtx.unsupportedNotice && (
              <div className="alert alert-warning" role="status">
                <AlertTriangle size={17} className="alert-icon" aria-hidden="true" />
                <div className="alert-content text-sm">
                  <strong>Service / Consulting Invoice:</strong> {pCtx.unsupportedNotice}
                </div>
              </div>
            )}
            <div className="field">
              <label htmlFor="detail-issue-desc" className="field-label">Describe the product issue *</label>
              <IssueTextarea
                id="detail-issue-desc"
                value={issueForm.issue_description}
                onChange={(e) => setIssueForm((p) => ({ ...p, issue_description: e.target.value }))}
                placeholder={pCtx.placeholder}
                rows={4}
                maxLength={2000}
                required
              />
            </div>
            <div className="form-grid-3">
              <label className="field"><span className="field-label">Issue start date</span><input type="date" className="input" value={issueForm.issue_start_date} onChange={(e) => setIssueForm((p) => ({ ...p, issue_start_date: e.target.value }))} /></label>
              {pCtx.showPhysicalDamage && (
                <label className="field"><span className="field-label">Physical damage</span><select className="select" value={issueForm.reported_damage} onChange={(e) => setIssueForm((p) => ({ ...p, reported_damage: e.target.value }))}><option value="unknown">Not sure</option><option value="no">No</option><option value="yes">Yes</option></select></label>
              )}
              {pCtx.showLiquidDamage && (
                <label className="field"><span className="field-label">Liquid damage</span><select className="select" value={issueForm.liquid_damage} onChange={(e) => setIssueForm((p) => ({ ...p, liquid_damage: e.target.value }))}><option value="unknown">Not sure</option><option value="no">No</option><option value="yes">Yes</option></select></label>
              )}
            </div>
            <div className="inline-actions">
              <button type="submit" className="btn btn-primary" disabled={running}>
                {running ? <><Loader2 size={15} style={{ animation: 'spin 0.9s linear infinite' }} /> Running Agent...</> : <><Play size={15} /> Analyse Warranty</>}
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => api.updatePersistentClaim(claimId, issueForm)}>Save Draft</button>
            </div>
          </form>
        );
      })()}

      {tab === 'agent' && (
        <div className="stack-sm">
          <AgentProgressTrace
            steps={(agentLive?.steps || claim.agent_activity || []).map((s, idx) => ({
              step_id: s.step_id || `step-${idx}`,
              tool_name: s.tool_name,
              title: s.title,
              status: s.status,
              action_summary: s.action_summary || s.activity_summary || '',
              result_summary: s.result_summary || null,
              decision_note: s.decision_note || null,
              sources_found: s.sources_found,
              started_at: s.started_at,
              completed_at: s.completed_at,
              retry_count: s.retry_count || 0,
            }))}
            runState={agentLive?.run_state || claim.investigation_status || 'idle'}
          />
          {agentLive?.run_state === 'requires_user_input' && (
            <section className="card stack-sm" style={{ borderColor: 'var(--warning-border)', background: 'var(--warning-bg)' }} role="status">
              <div className="inline-actions" style={{ gap: 8 }}>
                <AlertTriangle size={18} color="var(--warning-text)" aria-hidden="true" />
                <strong style={{ color: 'var(--warning-text)' }}>More information is required</strong>
              </div>
              <p className="text-sm">We need a few more details about your product before we can continue the warranty investigation.</p>
              <div className="inline-actions">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => {
                    setTab('overview');
                    window.setTimeout(() => document.getElementById('detail-issue-desc')?.focus(), 60);
                  }}
                >
                  <Edit3 size={14} aria-hidden="true" /> Provide More Information
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={running} onClick={() => startInvestigation(null, { useFallbackModel: false })}>
                  <RotateCcw size={14} aria-hidden="true" /> Try Again
                </button>
              </div>
            </section>
          )}
          {(agentLive?.run_state === 'failed' || agentLive?.run_state === 'cancelled') && agentLive?.error_message && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
              <div className="alert-content stack-sm">
                <div>{agentLive.error_message}</div>
                <div className="inline-actions">
                  <button type="button" className="btn btn-primary btn-sm" disabled={running} onClick={() => startInvestigation(null, { useFallbackModel: false })}>
                    <RotateCcw size={14} aria-hidden="true" /> Try Again
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTab('overview')}>
                    <Edit3 size={14} aria-hidden="true" /> Provide More Information
                  </button>
                  {agentLive.can_retry_fallback && (
                    <button type="button" className="btn btn-secondary btn-sm" disabled={running} onClick={() => startInvestigation(null, { useFallbackModel: true })}>
                      <Sparkles size={14} aria-hidden="true" /> Retry with Lighter Model
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}
          {(agentLive?.adaptive_decisions?.length > 0 || assess?.adaptive_decisions?.length > 0) && (
            <div className="alert alert-warning">
              <GitBranch size={16} className="alert-icon" aria-hidden="true" />
              <div className="text-sm">{(agentLive?.adaptive_decisions || assess?.adaptive_decisions || []).join(' · ')}</div>
            </div>
          )}
        </div>
      )}

      {tab === 'assessment' && (
        assess ? (
          <div className="stack-md">
            <div className="card stack-sm">
              <h3 className="card-title">Preliminary Assessment</h3>
              <p className="text-sm">{assess.eligibility?.summary}</p>
              <p className="text-muted text-sm">{assess.eligibility?.reasoning}</p>
            </div>
            <div className="card stack-sm">
              <h3 className="card-title">Personalised Action Plan (Saved to Database)</h3>
              {(claim.recommended_actions || []).map((act, idx) => (
                <label key={idx} style={{ display: 'flex', gap: 10, alignItems: 'center', fontSize: 14, cursor: 'pointer' }}>
                  <input type="checkbox" checked={Boolean(claim.action_plan_state?.[String(idx)])} onChange={(e) => handleToggleAction(idx, e.target.checked)} />
                  <span>{act}</span>
                </label>
              ))}
            </div>
            <div className="card stack-sm">
              <h3 className="card-title">Retrieved Sources</h3>
              <CollapsibleSourceList sources={claim.research_sources || []} />
            </div>
          </div>
        ) : (
          <div className="card text-muted text-sm">Run the AI agent investigation first to generate an assessment.</div>
        )
      )}

      {tab === 'documents' && (
        <div className="card stack-md">
          <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
            <h3 className="card-title">Claim PDF &amp; Email Draft</h3>
            {assess && (
              <a href={api.getPersistentClaimPdfUrl(claimId, resolved)} className="btn btn-primary btn-sm" download>
                <Download size={14} /> Download Warranty Claim Report PDF
              </a>
            )}
          </div>
          <div className="form-grid">
            <label className="field"><span className="field-label">Email type</span><select className="select" value={emailPurpose} onChange={(e) => setEmailPurpose(e.target.value)}><option value="warranty_claim">Initial Warranty Claim</option><option value="warranty_clarification">Terms Clarification</option><option value="inspection_request">Inspection Request</option><option value="rejection_followup">Rejection Follow-Up</option></select></label>
            <label className="field"><span className="field-label">Recipient email (optional)</span><input type="email" className="input" value={emailRecipient} onChange={(e) => setEmailRecipient(e.target.value)} /></label>
          </div>
          <div className="field">
            <label htmlFor="detail-email-issue-override" className="field-label">Reported issue description (editable)</label>
            <IssueTextarea
              id="detail-email-issue-override"
              rows={3}
              maxLength={2000}
              value={emailIssueOverride}
              onChange={(e) => setEmailIssueOverride(e.target.value)}
              placeholder="Describe what happens when you use the product..."
            />
          </div>
          {emailClarification && (
            <div className="card-subtle stack-sm" style={{ borderColor: 'var(--warning-border)', background: 'var(--warning-bg)' }} role="status">
              <strong className="text-sm" style={{ color: 'var(--warning-text)' }}>Clarification needed before drafting a claim email</strong>
              <p className="text-sm">{emailClarification.clarification_message}</p>
              {emailClarification.clarification_questions?.length > 0 && (
                <ul className="text-sm" style={{ paddingLeft: 18 }}>
                  {emailClarification.clarification_questions.map((q, idx) => <li key={idx}>{q}</li>)}
                </ul>
              )}
              <div className="inline-actions">
                <button type="button" className="btn btn-primary btn-sm" disabled={emailBusy} onClick={() => handleGenerateEmail({ issueOverride: emailIssueOverride })}>
                  Update Issue &amp; Generate Email
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={emailBusy} onClick={() => handleGenerateEmail({ allowCautiousDraft: true, issueOverride: emailIssueOverride })}>
                  Continue with Cautious Draft
                </button>
              </div>
            </div>
          )}
          <button type="button" className="btn btn-dark btn-sm" style={{ alignSelf: 'flex-start' }} onClick={() => handleGenerateEmail()} disabled={!assess || emailBusy}>
            <Mail size={14} /> {emailBusy ? 'Generating...' : emailDraft ? 'Regenerate Draft' : 'Generate Email Draft'}
          </button>
          {emailDraft && (
            <div className="stack-sm">
              <input className="input" value={emailDraft.subject} onChange={(e) => setClaim((p) => ({ ...p, email_draft: { ...p.email_draft, subject: e.target.value } }))} />
              <textarea className="textarea font-mono" style={{ minHeight: 280, fontSize: 13 }} value={emailDraft.body} onChange={(e) => setClaim((p) => ({ ...p, email_draft: { ...p.email_draft, body: e.target.value } }))} />
              <div className="inline-actions">
                <button type="button" className="btn btn-primary btn-sm" onClick={handleSaveEmailEdit}>{copied === 'saved' ? <CheckCircle2 size={14} /> : null} Save Edited Draft</button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    const launch = buildMailtoLaunch({
                      recipient: emailDraft.recipient || emailRecipient,
                      subject: emailDraft.subject,
                      body: emailDraft.body,
                    });
                    if (!launch.recipientValid) {
                      setMailtoNotice('The recipient email format looks invalid. Please fix or clear it before opening your mail client.');
                      return;
                    }
                    if (launch.isTooLong) {
                      setMailtoNotice('This draft is too long for a mailto link, so only recipient and subject were pre-filled. Use Copy Email, Gmail Compose, or Download .eml Draft.');
                    } else {
                      setMailtoNotice('Opening your mail app. Please manually attach your downloaded Warranty Claim Report PDF before sending.');
                    }
                    window.location.href = launch.url;
                  }}
                >
                  <Mail size={14} aria-hidden="true" /> Open Mail Client
                </button>
                <a
                  href={buildGmailComposeUrl({
                    recipient: emailDraft.recipient || emailRecipient,
                    subject: emailDraft.subject,
                    body: emailDraft.body,
                  })}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary btn-sm"
                >
                  <ExternalLink size={14} aria-hidden="true" /> Open Gmail Compose
                </a>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() =>
                    downloadEmlDraft({
                      recipient: emailDraft.recipient || emailRecipient,
                      subject: emailDraft.subject,
                      body: emailDraft.body,
                      filename: `Claim_Email_${claim.claim_reference || 'draft'}.eml`,
                    })
                  }
                >
                  <Download size={14} aria-hidden="true" /> Download .eml Draft
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('email', `Subject: ${emailDraft.subject}\n\n${emailDraft.body}`)}><Copy size={14} /> {copied === 'email' ? 'Copied' : 'Copy Email'}</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('subject', emailDraft.subject)}><Copy size={14} /> {copied === 'subject' ? 'Copied' : 'Copy Subject'}</button>
                {(emailDraft.recipient || emailRecipient) && (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('recipient', emailDraft.recipient || emailRecipient)}><Copy size={14} /> {copied === 'recipient' ? 'Copied' : 'Copy Recipient'}</button>
                )}
              </div>
              {mailtoNotice && <div className="alert alert-info text-sm" role="status">{mailtoNotice}</div>}
              <p className="text-sm text-muted">Note: Browser mail links cannot attach files automatically. Manually attach the downloaded Warranty Claim Report PDF before sending.</p>
            </div>
          )}
        </div>
      )}

      {tab === 'rejection' && (
        <div className="card stack-md">
          <div className="inline-actions"><ShieldQuestion size={18} /><h3 className="card-title">Rejection Assist — Response Analysis</h3></div>
          <p className="card-subtitle">
            Paste the rejection or support response you received so we can compare it with your claim and prepare a contextual follow-up reply.
          </p>
          <form className="stack-sm" onSubmit={handleRejection}>
            <div className="field">
              <label htmlFor="detail-rej-input" className="field-label">Paste the manufacturer&apos;s response</label>
              <IssueTextarea
                id="detail-rej-input"
                value={rejText}
                onChange={(e) => setRejText(e.target.value)}
                placeholder="Paste the exact rejection email or service job-sheet response here..."
                rows={5}
                maxLength={3000}
                required
                disabled={rejBusy}
              />
            </div>
            <div className="inline-actions">
              <button type="submit" className="btn btn-primary btn-sm" disabled={!assess || rejBusy || rejText.trim().length < 10}>
                {rejBusy ? (
                  <><Loader2 size={14} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" /> {rejStatus || 'Analysing response...'}</>
                ) : (
                  'Generate Reply'
                )}
              </button>
              {rejText && (
                <button type="button" className="btn btn-secondary btn-sm" disabled={rejBusy} onClick={() => setRejText('')}>
                  Clear
                </button>
              )}
            </div>
          </form>

          {claim.rejection_analysis && (() => {
            const effRecipient = rejReply.recipient !== '' ? rejReply.recipient : '';
            const effSubject = rejReply.subject || claim.rejection_analysis.followup_email_subject || '';
            const effBody = rejReply.body || claim.rejection_analysis.followup_email_body || '';
            return (
              <div className="card-subtle stack-md">
                <div className="stack-sm">
                  <strong>Analysis summary:</strong>
                  <p className="text-sm">{claim.rejection_analysis.summary}</p>
                  <strong>Comparison against retrieved evidence:</strong>
                  <p className="text-sm text-muted">{claim.rejection_analysis.policy_comparison}</p>
                </div>

                <div className="stack-sm">
                  <label className="field">
                    <span className="field-label">Recipient (optional — enter verified support email)</span>
                    <input type="email" className="input" value={effRecipient} onChange={(e) => setRejReply((p) => ({ ...p, recipient: e.target.value, subject: effSubject, body: effBody }))} placeholder="Paste official support email address" />
                  </label>
                  <label className="field">
                    <span className="field-label">Subject</span>
                    <input type="text" className="input" value={effSubject} onChange={(e) => setRejReply((p) => ({ ...p, subject: e.target.value, body: effBody }))} />
                  </label>
                  <label className="field">
                    <span className="field-label">Follow-up reply body (editable)</span>
                    <textarea className="textarea font-mono" style={{ minHeight: 200, fontSize: 13 }} value={effBody} onChange={(e) => setRejReply((p) => ({ ...p, body: e.target.value, subject: effSubject }))} />
                  </label>
                  <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8 }}>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCopy('rej-reply', effBody)}>
                      <Copy size={14} aria-hidden="true" /> {copied === 'rej-reply' ? 'Reply Copied' : 'Copy Reply'}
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
                          setRejNotice('Opening your default mail client with your reply pre-filled. Review and send manually.');
                        }
                        window.location.href = launch.url;
                      }}
                    >
                      <Mail size={14} aria-hidden="true" /> Compose Email
                    </button>
                    <button type="button" className="btn btn-secondary btn-sm" disabled={rejBusy || rejText.trim().length < 10} onClick={handleRejection}>
                      <RotateCcw size={14} aria-hidden="true" /> Regenerate Reply
                    </button>
                  </div>
                  {rejNotice && <div className="alert alert-info text-sm" role="status">{rejNotice}</div>}
                </div>
              </div>
            );
          })()}
        </div>
      )}

      {tab === 'timeline' && (
        <div className="card stack-sm">
          <h3 className="card-title">Claim History Timeline</h3>
          {(claim.history || []).map((h) => (
            <div key={h.id} className="card-subtle">
              <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
                <strong className="text-sm">{h.new_status.replaceAll('_', ' ')}</strong>
                <span className="badge badge-neutral">{h.update_source} · {h.created_at.slice(0, 10)}</span>
              </div>
              <div className="text-muted text-sm mt-2">{h.note}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
