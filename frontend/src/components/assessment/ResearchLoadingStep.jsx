import { useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Edit3,
  GitBranch,
  RotateCcw,
  Sparkles,
  StopCircle,
} from 'lucide-react';
import { AgentProgressTrace } from './AgentProgressTrace';
import { useClaim } from '../../context/ClaimContext';

export function ResearchLoadingStep() {
  const {
    agentStatus,
    correctedInvoice,
    issueDescription,
    loading,
    error,
    runAssessment,
    submitClarification,
    cancelAgentRun,
    setStep,
    isDemoClaim,
  } = useClaim();

  const [clarifyAnswers, setClarifyAnswers] = useState({});
  const [clarifyError, setClarifyError] = useState(null);

  const steps = agentStatus?.steps || [];
  const decisions = Array.from(new Set(agentStatus?.adaptive_decisions || []));
  const questions = agentStatus?.clarification_questions || [];
  const runState = agentStatus?.run_state || (loading.assess ? 'running' : 'idle');
  const assessError = error?.scope === 'assess' ? error.message : agentStatus?.error_message;
  const canRetryFallback = Boolean(agentStatus?.can_retry_fallback || error?.fallbackEligible);

  // Deduplicate internal Scenario X prefixes cleanly for end users
  const cleanDecisionText = (d) =>
    String(d || '').replace(/^Scenario\s+[A-Z]\s*[—-]\s*/i, '');

  const missingLabels = questions.map((q) =>
    q.field === 'product_name' ? 'Product name' : q.field === 'brand' ? 'Brand / manufacturer' : q.field.replaceAll('_', ' ')
  );

  return (
    <div className="stack-md" aria-live="polite">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 style={{ fontSize: 'var(--text-h3)', fontWeight: 700 }}>
            Warranty Investigation
            {isDemoClaim && <span className="badge badge-warning" style={{ marginLeft: 8 }}>DEMO FIXTURE</span>}
          </h2>
          <p className="text-muted text-sm">
            {correctedInvoice.product_name || 'Product'} ·{' '}
            {issueDescription ? issueDescription.slice(0, 72) + (issueDescription.length > 72 ? '…' : '') : 'Reviewing reported issue'}
          </p>
        </div>

        <div className="inline-actions">
          {loading.assess && (
            <button type="button" className="btn btn-danger-outline btn-sm" onClick={cancelAgentRun}>
              <StopCircle size={15} aria-hidden="true" /> <span>Cancel</span>
            </button>
          )}
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep(3)} disabled={loading.assess}>
            <ArrowLeft size={15} aria-hidden="true" /> <span>Back</span>
          </button>
        </div>
      </div>

      {/* Single Compact Interactive Progress Trace */}
      <AgentProgressTrace steps={steps} runState={runState} />

      {/* SINGLE COMPACT RECOVERY PANEL when more information is required */}
      {runState === 'requires_user_input' && (
        <section
          className="card stack-sm"
          style={{ borderColor: 'var(--warning-border)', background: 'var(--warning-bg)' }}
          role="status"
        >
          <div className="inline-actions" style={{ gap: 8 }}>
            <AlertTriangle size={18} color="var(--warning-text)" aria-hidden="true" />
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--warning-text)' }}>
              More information is required
            </h3>
          </div>
          <p className="text-sm">
            We need a few more details about your product before we can continue the warranty investigation.
          </p>
          {missingLabels.length > 0 && (
            <div className="inline-actions" style={{ gap: 6, flexWrap: 'wrap' }}>
              {missingLabels.map((lbl) => (
                <span key={lbl} className="badge badge-warning">Missing: {lbl}</span>
              ))}
            </div>
          )}

          {questions.length > 0 && (
            <form
              className="stack-sm mt-2"
              noValidate
              onSubmit={(e) => {
                e.preventDefault();
                for (const q of questions) {
                  if (q.required && !String(clarifyAnswers[q.field] || '').trim()) {
                    setClarifyError(`Please answer: ${q.question}`);
                    window.setTimeout(() => document.getElementById(`clarify-${q.id}`)?.focus(), 40);
                    return;
                  }
                }
                setClarifyError(null);
                const cleaned = {};
                Object.entries(clarifyAnswers).forEach(([k, v]) => {
                  cleaned[k] = String(v || '').trim();
                });
                submitClarification(cleaned);
              }}
            >
              {clarifyError && (
                <div className="alert alert-error text-sm" role="alert">{clarifyError}</div>
              )}
              {questions.map((q) => (
                <div key={q.id} className="field">
                  <label htmlFor={`clarify-${q.id}`} className="field-label">{q.question}</label>
                  <span className="field-hint">{q.reason}</span>
                  <input
                    id={`clarify-${q.id}`}
                    type="text"
                    className="input"
                    required={q.required}
                    value={clarifyAnswers[q.field] || ''}
                    onChange={(e) => {
                      setClarifyAnswers((p) => ({ ...p, [q.field]: e.target.value }));
                      if (clarifyError) setClarifyError(null);
                    }}
                  />
                </div>
              ))}
              <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8 }}>
                <button type="submit" className="btn btn-primary btn-sm" disabled={loading.assess}>
                  Resume Investigation
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep(2)}>
                  <Edit3 size={14} aria-hidden="true" /> <span>Provide More Information</span>
                </button>
                <button type="button" className="btn btn-secondary btn-sm" disabled={loading.assess} onClick={() => runAssessment({ useFallbackModel: false })}>
                  <RotateCcw size={14} aria-hidden="true" /> <span>Try Again</span>
                </button>
              </div>
            </form>
          )}

          {questions.length === 0 && (
            <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8 }}>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => setStep(2)}>
                <Edit3 size={14} aria-hidden="true" /> <span>Provide More Information</span>
              </button>
              <button type="button" className="btn btn-secondary btn-sm" disabled={loading.assess} onClick={() => runAssessment({ useFallbackModel: false })}>
                <RotateCcw size={14} aria-hidden="true" /> <span>Try Again</span>
              </button>
            </div>
          )}
        </section>
      )}

      {/* Recoverable Error State + Lighter Model Fallback Option */}
      {(runState === 'failed' || runState === 'cancelled') && assessError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content stack-sm">
            <div>
              <div className="alert-title">{runState === 'cancelled' ? 'Investigation cancelled' : 'Investigation interrupted'}</div>
              <div>{assessError} Your invoice details and completed steps are preserved.</div>
            </div>
            <div className="inline-actions">
              <button type="button" className="btn btn-primary btn-sm" disabled={loading.assess} onClick={() => runAssessment({ useFallbackModel: false })}>
                <RotateCcw size={14} aria-hidden="true" /> <span>Try Again</span>
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep(2)}>
                <Edit3 size={14} aria-hidden="true" /> <span>Provide More Information</span>
              </button>
              {canRetryFallback && (
                <button type="button" className="btn btn-secondary btn-sm" disabled={loading.assess} onClick={() => runAssessment({ useFallbackModel: true })}>
                  <Sparkles size={14} aria-hidden="true" /> <span>Retry with Lighter Model</span>
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {decisions.length > 0 && runState !== 'requires_user_input' && (
        <div className="agent-branch-note text-sm">
          <div className="inline-actions" style={{ marginBottom: 4 }}>
            <GitBranch size={15} aria-hidden="true" />
            <strong>Investigation notes</strong>
          </div>
          <ul style={{ paddingLeft: 18 }}>
            {decisions.map((d, i) => <li key={i}>{cleanDecisionText(d)}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
