import { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  Clock,
  HelpCircle,
  Loader2,
  RefreshCw,
  SkipForward,
  XCircle,
} from 'lucide-react';

function calcDuration(startIso, endIso) {
  if (!startIso || !endIso) return null;
  const s = Date.parse(startIso);
  const e = Date.parse(endIso);
  if (Number.isNaN(s) || Number.isNaN(e) || e < s) return null;
  const ms = e - s;
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
}

function StageGlyph({ status }) {
  if (status === 'completed') return <CheckCircle2 size={15} color="var(--success)" aria-hidden="true" />;
  if (status === 'running') return <Loader2 size={15} color="var(--accent-secondary)" style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />;
  if (status === 'retrying') return <RefreshCw size={15} color="var(--warning)" style={{ animation: 'spin 1.1s linear infinite' }} aria-hidden="true" />;
  if (status === 'failed') return <XCircle size={15} color="var(--error)" aria-hidden="true" />;
  if (status === 'requires_user_input') return <HelpCircle size={15} color="var(--warning)" aria-hidden="true" />;
  if (status === 'skipped') return <SkipForward size={15} color="var(--text-muted)" aria-hidden="true" />;
  return <Clock size={15} color="var(--text-muted)" aria-hidden="true" />;
}

export function AgentProgressTrace({ steps = [], runState = 'idle', activeMessage = '' }) {
  const [selectedId, setSelectedId] = useState(null);
  const [showDetails, setShowDetails] = useState(false);

  const completed = steps.filter((s) => s.status === 'completed' || s.status === 'skipped').length;
  const total = steps.length;
  const pct = total > 0 ? Math.round((completed / total) * 100) : null;
  const activeStep =
    steps.find((s) => s.status === 'retrying') ||
    steps.find((s) => s.status === 'running') ||
    steps.find((s) => s.status === 'requires_user_input') ||
    steps.find((s) => s.status === 'failed') ||
    (runState === 'completed' ? steps[steps.length - 1] : steps[0]);

  const inspected = steps.find((s) => s.step_id === selectedId) || activeStep;
  const isFinished = runState === 'completed';
  const isRetrying = steps.some((s) => s.status === 'retrying');

  const headline =
    isFinished
      ? 'Investigation completed'
      : runState === 'failed'
        ? 'Investigation paused — recoverable error'
        : runState === 'cancelled'
          ? 'Investigation cancelled'
          : runState === 'requires_user_input'
            ? 'Waiting for your confirmation'
            : isRetrying
              ? 'Reconnecting to the AI service...'
              : activeStep?.title || 'Preparing warranty investigation';

  return (
    <div className="card stack-md" aria-live="polite">
      {/* Top status summary */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
        <div className="inline-actions" style={{ gap: 10 }}>
          <StageGlyph status={isFinished ? 'completed' : runState === 'failed' ? 'failed' : isRetrying ? 'retrying' : runState === 'running' ? 'running' : 'pending'} />
          <div>
            <div style={{ fontWeight: 700, fontSize: '1rem' }}>{headline}</div>
            <div className="text-muted text-sm">
              {activeMessage || inspected?.result_summary || inspected?.error_message || inspected?.action_summary || 'Monitoring actual backend tool execution.'}
            </div>
          </div>
        </div>

        <div className="inline-actions" style={{ gap: 8 }}>
          {total > 0 && (
            <span className="badge badge-neutral font-mono" style={{ fontVariantNumeric: 'tabular-nums' }}>
              {completed}/{total} stages{pct !== null ? ` (${pct}%)` : ''}
            </span>
          )}
          <span className={`badge ${isFinished ? 'badge-success' : runState === 'failed' || runState === 'cancelled' ? 'badge-error' : isRetrying || runState === 'requires_user_input' ? 'badge-warning' : 'badge-dark'}`}>
            {runState.replaceAll('_', ' ')}
          </span>
        </div>
      </div>

      {/* Horizontal segmented progress bar (responsive wrap on small screens) */}
      {total > 0 && (
        <div className="agent-seg-grid" role="tablist" aria-label="Agent execution stages">
          {steps.map((st, idx) => {
            const isSelected = inspected?.step_id === st.step_id;
            const segColor =
              st.status === 'completed'
                ? 'var(--success)'
                : st.status === 'running'
                  ? 'var(--cta-bg)'
                  : st.status === 'retrying'
                    ? 'var(--warning)'
                    : st.status === 'failed'
                      ? 'var(--error)'
                      : st.status === 'requires_user_input'
                        ? 'var(--warning)'
                        : st.status === 'skipped'
                          ? 'var(--border-strong)'
                          : 'var(--border)';

            return (
              <button
                key={st.step_id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => setSelectedId(st.step_id)}
                className={`agent-seg-btn ${isSelected ? 'selected' : ''} ${st.status === 'running' || st.status === 'retrying' ? 'pulsing' : ''}`}
                title={`${idx + 1}. ${st.title} (${st.status})`}
              >
                <span className="agent-seg-bar" style={{ background: segColor }} aria-hidden="true" />
                <span className="agent-seg-label">
                  <StageGlyph status={st.status} />
                  <span>{st.title.split('&')[0].trim()}</span>
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Selected stage compact detail readout */}
      {inspected && (
        <div className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="inline-actions" style={{ gap: 8 }}>
              <strong className="text-sm">{inspected.title}</strong>
              <span className="badge badge-neutral">{inspected.status.replaceAll('_', ' ')}</span>
              {inspected.retry_count > 0 && (
                <span className="badge badge-warning">Retry {inspected.retry_count}</span>
              )}
              {calcDuration(inspected.started_at, inspected.completed_at) && (
                <span className="text-muted font-mono" style={{ fontSize: '0.75rem' }}>
                  {calcDuration(inspected.started_at, inspected.completed_at)}
                </span>
              )}
            </div>
            <p className="text-muted text-sm mt-2">
              {inspected.result_summary || inspected.error_message || inspected.action_summary}
            </p>
            {inspected.decision_note && inspected.status !== 'pending' && (
              <p className="text-sm" style={{ marginTop: 4, fontWeight: 600, color: 'var(--warning-text)' }}>
                {inspected.decision_note}
              </p>
            )}
          </div>
          {inspected.status === 'failed' && (
            <AlertCircle size={18} color="var(--error)" aria-hidden="true" style={{ flexShrink: 0 }} />
          )}
        </div>
      )}

      {/* Collapsed execution details drawer */}
      {total > 0 && (
        <div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            aria-expanded={showDetails}
            onClick={() => setShowDetails((v) => !v)}
          >
            <ChevronDown
              size={14}
              aria-hidden="true"
              style={{ transform: showDetails ? 'rotate(180deg)' : 'rotate(0deg)', transition: 'transform 200ms ease' }}
            />
            <span>{showDetails ? 'Hide execution details' : 'View execution details'}</span>
          </button>

          {showDetails && (
            <div className="stack-sm mt-3 fade-in">
              {steps.map((s) => (
                <div
                  key={s.step_id}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: 10,
                    padding: '9px 12px',
                    borderRadius: 'var(--radius-sm)',
                    border: '1px solid var(--border-subtle)',
                    background: 'var(--surface-subtle)',
                    fontSize: '0.84rem',
                    flexWrap: 'wrap',
                  }}
                >
                  <span className="inline-actions" style={{ gap: 8 }}>
                    <StageGlyph status={s.status} />
                    <strong>{s.title}</strong>
                  </span>
                  <span className="inline-actions" style={{ gap: 8 }}>
                    {typeof s.sources_found === 'number' && s.sources_found > 0 && (
                      <span className="text-muted">{s.sources_found} source(s)</span>
                    )}
                    {calcDuration(s.started_at, s.completed_at) && (
                      <span className="font-mono text-muted" style={{ fontSize: '0.74rem' }}>
                        {calcDuration(s.started_at, s.completed_at)}
                      </span>
                    )}
                    <span className="badge badge-neutral">{s.status.replaceAll('_', ' ')}</span>
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
