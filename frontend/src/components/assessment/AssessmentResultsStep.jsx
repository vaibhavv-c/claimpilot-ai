import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  FileText,
  GitBranch,
  Globe,
  Headphones,
  HelpCircle,
  Info,
  Package,
  ShieldAlert,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { CollapsibleSourceList } from './CollapsibleSourceList';
import { useClaim } from '../../context/ClaimContext';
import { useTheme } from '../../context/ThemeContext';
import { api } from '../../services/api';
import { formatSourceTitle, getCleanDomain, getSafeSourceHref } from '../../utils/sourceFormat';

function getStatusMeta(status) {
  if (status === 'POTENTIALLY_ELIGIBLE') {
    return { cls: 'eligible', label: 'Potentially Eligible', icon: CheckCircle2 };
  }
  if (status === 'POTENTIALLY_NOT_COVERED' || status === 'POTENTIALLY_EXCLUDED') {
    return {
      cls: 'not-covered',
      label: status === 'POTENTIALLY_EXCLUDED' ? 'Potentially Excluded' : 'Potentially Not Covered',
      icon: XCircle,
    };
  }
  if (status === 'MANUFACTURER_INSPECTION_REQUIRED') {
    return { cls: 'insufficient', label: 'Inspection Required', icon: AlertTriangle };
  }
  return { cls: 'insufficient', label: 'Insufficient Information', icon: AlertTriangle };
}

function computeTimelineProgress(warranty) {
  if (!warranty?.start_date || !warranty?.end_date || !warranty?.reference_date) return null;
  const start = Date.parse(warranty.start_date);
  const end = Date.parse(warranty.end_date);
  const now = Date.parse(warranty.reference_date);
  if (Number.isNaN(start) || Number.isNaN(end) || Number.isNaN(now) || end <= start) return null;
  return Math.max(2, Math.min(100, Math.round(((now - start) / (end - start)) * 100)));
}

function deduplicateSources(sources) {
  const seen = new Set();
  const unique = [];
  for (const src of sources || []) {
    const key = String(src.url || src.source_id || '').trim().toLowerCase().replace(/\/+$/, '');
    if (key && seen.has(key)) continue;
    if (key) seen.add(key);
    unique.push(src);
  }
  return unique;
}

function AccordionItem({ id, title, icon, count, badgeLabel, badgeClass, isOpen, onToggle, children }) {
  const panelId = `ev-panel-${id}`;
  const HeaderIcon = icon;
  return (
    <div className={`ev-accordion ${isOpen ? 'open' : ''}`}>
      <button
        type="button"
        className="ev-accordion-trigger"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={onToggle}
      >
        <span className="inline-actions" style={{ gap: 10, minWidth: 0 }}>
          <HeaderIcon size={17} color="var(--text-secondary)" aria-hidden="true" style={{ flexShrink: 0 }} />
          <span>{title}</span>
          {typeof count === 'number' && <span className="badge badge-neutral">{count}</span>}
          {badgeLabel && <span className={`badge ${badgeClass || 'badge-neutral'}`}>{badgeLabel}</span>}
        </span>
        <ChevronDown
          size={17}
          color="var(--text-muted)"
          aria-hidden="true"
          style={{
            flexShrink: 0,
            transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform 200ms ease',
          }}
        />
      </button>
      {isOpen && (
        <div id={panelId} role="region" className="ev-accordion-body fade-in">
          {children}
        </div>
      )}
    </div>
  );
}

export function AssessmentResultsStep() {
  const { assessment, setStep, fetchReport, toggleChecklist, loading } = useClaim();
  const { resolved } = useTheme();
  const [openAccordions, setOpenAccordions] = useState({});
  const [showAllFindings, setShowAllFindings] = useState(false);
  const [showAllSources, setShowAllSources] = useState(false);

  const uniqueSources = useMemo(
    () => deduplicateSources(assessment?.sources || []),
    [assessment?.sources]
  );

  if (!assessment) {
    return (
      <div className="card stack-md">
        <p className="text-muted">No completed assessment found yet. Please describe your issue to launch the agent.</p>
        <div>
          <button type="button" className="btn btn-primary" onClick={() => setStep(3)}>
            Go to Describe Issue
          </button>
        </div>
      </div>
    );
  }

  const {
    claim_id,
    invoice,
    warranty,
    eligibility,
    evidence = [],
    support_channels = [],
    evidence_checklist = [],
    completeness_completed = 0,
    completeness_total = 0,
    agent_trace = [],
    adaptive_decisions = [],
    active_scenario,
    extended_warranty_notes = [],
    coverage_conditions = [],
    exclusions = [],
    missing_information = [],
    warnings = [],
    next_steps = [],
  } = assessment;

  const meta = getStatusMeta(eligibility.status);
  const StatusIcon = meta.icon;
  const progressPct = computeTimelineProgress(warranty);

  // Build concise, factual Key Findings (verified facts first, critical exclusions highlighted)
  const keyFindings = [
    {
      kind: 'verified',
      icon: Package,
      label: 'Product Identified',
      text: [invoice.brand || invoice.manufacturer, invoice.product_name, invoice.model_number].filter(Boolean).join(' · ') || 'Product details not fully confirmed',
    },
    {
      kind: warranty.status === 'Active' ? 'verified' : warranty.status === 'Expired' ? 'exclusion' : 'uncertain',
      icon: Calendar,
      label: 'Warranty Period',
      text: warranty.end_date
        ? `${warranty.status} (${warranty.start_date || 'Unknown'} to ${warranty.end_date}${warranty.is_provisional ? ' · provisional' : ''})`
        : 'Cannot calculate definitive end date without verified purchase date and duration.',
    },
    {
      kind: uniqueSources.some((s) => s.is_official && !s.is_demo) ? 'verified' : 'uncertain',
      icon: Globe,
      label: 'Policy Evidence',
      text: uniqueSources.some((s) => s.is_official && !s.is_demo)
        ? `${uniqueSources.filter((s) => s.is_official && !s.is_demo).length} official manufacturer page(s) retrieved (${uniqueSources.length} total).`
        : uniqueSources.length > 0
          ? `${uniqueSources.length} source(s) retrieved — official regional policy unconfirmed.`
          : 'No usable warranty policy sources were retrieved.',
    },
    ...(exclusions.length > 0
      ? [{
          kind: 'exclusion',
          icon: ShieldAlert,
          label: 'Potential Exclusion',
          text: exclusions[0].statement,
        }]
      : []),
    ...(coverage_conditions.length > 0
      ? [{
          kind: 'info',
          icon: CheckCircle2,
          label: 'Coverage Condition',
          text: coverage_conditions[0].statement,
        }]
      : []),
    ...(invoice.purchase_date
      ? [{
          kind: 'verified',
          icon: FileText,
          label: 'Invoice Purchase Date',
          text: `${invoice.purchase_date}${invoice.invoice_number ? ` · Ref ${invoice.invoice_number}` : ''}`,
        }]
      : []),
  ];

  const visibleFindings = showAllFindings ? keyFindings : keyFindings.slice(0, 4);

  const missingGaps = [...(missing_information || []), ...(eligibility.uncertainties || [])];
  const hasMissingOrActions =
    evidence_checklist.length > 0 || next_steps.length > 0 || support_channels.length > 0;

  // Build dynamic accordion groups — only include categories with real data
  const accordionGroups = [
    (eligibility.invoice_fact_references || []).length > 0 && {
      id: 'invoice_facts',
      title: 'Invoice Facts',
      icon: FileText,
      count: eligibility.invoice_fact_references.length,
      badgeLabel: 'Verified from invoice',
      badgeClass: 'badge-success',
      body: (
        <ul className="fact-list mt-2">
          {eligibility.invoice_fact_references.map((fact, idx) => (
            <li key={idx}><span aria-hidden="true">•</span><span>{fact}</span></li>
          ))}
          <li><span aria-hidden="true">•</span><span><strong>Reported issue:</strong> {assessment.issue.description}</span></li>
        </ul>
      ),
    },
    (invoice.brand || invoice.product_name || invoice.model_number) && {
      id: 'product_id',
      title: 'Product Identification',
      icon: Package,
      badgeLabel: invoice.model_number ? 'Model confirmed' : 'Verify model',
      badgeClass: invoice.model_number ? 'badge-success' : 'badge-warning',
      body: (
        <div className="kv-grid mt-2">
          <div className="kv-item"><strong>Product</strong>{invoice.product_name || 'Not confirmed'}</div>
          <div className="kv-item"><strong>Brand / Manufacturer</strong>{invoice.manufacturer || invoice.brand || 'Not confirmed'}</div>
          <div className="kv-item"><strong>Model Number</strong>{invoice.model_number || 'Missing'}</div>
          <div className="kv-item"><strong>Serial / IMEI</strong>{invoice.serial_number || 'Not provided'}</div>
          <div className="kv-item"><strong>Category</strong>{invoice.product_category || 'Not specified'}</div>
          <div className="kv-item"><strong>Component Noted</strong>{assessment.issue.affected_component || 'General'}</div>
        </div>
      ),
    },
    evidence.length > 0 && {
      id: 'policy_evidence',
      title: 'Warranty Policy Evidence',
      icon: Globe,
      count: evidence.length,
      badgeLabel: evidence.some((e) => e.is_official && !e.is_demo) ? 'Official retrieved' : 'Check applicability',
      badgeClass: evidence.some((e) => e.is_official && !e.is_demo) ? 'badge-info' : 'badge-warning',
      body: (
        <ul className="fact-list mt-2">
          {evidence.map((ev) => (
            <li key={ev.source_id}>
              <span className="source-id" style={{ flexShrink: 0 }}>[{ev.citation_index}]</span>
              <span className="text-sm">
                <strong>{ev.domain}</strong> ({ev.verification_status}) — {ev.excerpt}
              </span>
            </li>
          ))}
        </ul>
      ),
    },
    coverage_conditions.length > 0 && {
      id: 'coverage',
      title: 'Coverage Conditions',
      icon: CheckCircle2,
      count: coverage_conditions.length,
      badgeLabel: 'Verified conditions',
      badgeClass: 'badge-success',
      body: (
        <ul className="fact-list mt-2">
          {coverage_conditions.map((c, idx) => (
            <li key={idx}>
              <span aria-hidden="true">•</span>
              <div>
                <div>{c.statement}</div>
                {c.evidence_ids?.length > 0 && (
                  <div className="inline-actions mt-2">{c.evidence_ids.map((id) => <span key={id} className="source-id">{id}</span>)}</div>
                )}
              </div>
            </li>
          ))}
        </ul>
      ),
    },
    exclusions.length > 0 && {
      id: 'exclusions',
      title: 'Potential Exclusions',
      icon: ShieldAlert,
      count: exclusions.length,
      badgeLabel: 'Review carefully',
      badgeClass: 'badge-error',
      body: (
        <ul className="fact-list mt-2">
          {exclusions.map((x, idx) => (
            <li key={idx}>
              <span aria-hidden="true">•</span>
              <div>
                <div>{x.statement}</div>
                {x.evidence_ids?.length > 0 && (
                  <div className="inline-actions mt-2">{x.evidence_ids.map((id) => <span key={id} className="source-id">{id}</span>)}</div>
                )}
              </div>
            </li>
          ))}
        </ul>
      ),
    },
    missingGaps.length > 0 && {
      id: 'missing',
      title: 'Missing Information & Uncertainties',
      icon: HelpCircle,
      count: missingGaps.length,
      badgeLabel: 'Needs confirmation',
      badgeClass: 'badge-warning',
      body: (
        <ul className="fact-list mt-2">
          {missingGaps.map((item, idx) => (
            <li key={idx}><span aria-hidden="true">•</span><span>{item}</span></li>
          ))}
        </ul>
      ),
    },
    eligibility.reasoning && {
      id: 'ai_interpretation',
      title: 'AI Interpretation',
      icon: Sparkles,
      badgeLabel: 'Preliminary reasoning',
      badgeClass: 'badge-info',
      body: (
        <div className="stack-sm mt-2">
          <p className="text-sm" style={{ lineHeight: 1.62 }}>{eligibility.reasoning}</p>
          {eligibility.supporting_evidence_ids?.length > 0 && (
            <div className="inline-actions">
              <span className="text-muted text-sm">Referenced sources:</span>
              {eligibility.supporting_evidence_ids.map((id) => (
                <span key={id} className="source-id">{id}</span>
              ))}
            </div>
          )}
        </div>
      ),
    },
    (agent_trace.length > 0 || adaptive_decisions.length > 0 || extended_warranty_notes.length > 0 || warnings.length > 0) && {
      id: 'investigation_details',
      title: 'Additional Investigation Details',
      icon: GitBranch,
      count: agent_trace.length || undefined,
      body: (
        <div className="stack-sm mt-2">
          {active_scenario && (
            <div className="text-sm"><strong>Agent path:</strong> {active_scenario}</div>
          )}
          {adaptive_decisions.length > 0 && (
            <ul className="text-sm" style={{ paddingLeft: 18 }}>
              {adaptive_decisions.map((d, i) => <li key={i}>{d}</li>)}
            </ul>
          )}
          {extended_warranty_notes.length > 0 && (
            <div className="alert alert-info">
              <Info size={16} className="alert-icon" aria-hidden="true" />
              <div className="text-sm">{extended_warranty_notes.join(' ')}</div>
            </div>
          )}
          {agent_trace.map((st) => (
            <div key={st.step_id} className="card-subtle text-sm" style={{ padding: '10px 12px' }}>
              <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
                <strong>{st.title} <span className="font-mono text-muted" style={{ fontSize: 11.5 }}>({st.tool_name})</span></strong>
                <span className="badge badge-neutral">{st.status}</span>
              </div>
              <div className="text-muted mt-2">{st.result_summary || st.action_summary}</div>
            </div>
          ))}
        </div>
      ),
    },
  ].filter(Boolean);

  const toggleAccordion = (id) => {
    setOpenAccordions((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const expandAll = () => {
    const next = {};
    accordionGroups.forEach((g) => { next[g.id] = true; });
    setOpenAccordions(next);
  };

  const collapseAll = () => setOpenAccordions({});

  const handlePrepareClaim = async () => {
    setStep(6);
    await fetchReport();
  };

  return (
    <div className="stack-lg">
      {/* SECTION A — Prominent Single Claim Assessment Summary */}
      <section className="card stack-md" aria-label="Claim assessment summary">
        <div className="results-header" style={{ marginBottom: 0 }}>
          <div>
            <div className="inline-actions">
              <h2 style={{ fontSize: 'var(--text-h3)', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>
                {invoice.product_name || 'Product Warranty Assessment'}
              </h2>
              {assessment.is_demo && <span className="badge badge-warning">DEMO FIXTURE</span>}
              {!assessment.is_demo && assessment.is_synthetic_sample && (
                <span className="badge badge-neutral">Synthetic Sample · Live AI</span>
              )}
            </div>
            <div className="results-meta">
              <span><strong>Brand:</strong> {invoice.manufacturer || invoice.brand || 'Not confirmed'}</span>
              <span><strong>Ref:</strong> <span className="font-mono">{assessment.claim_reference}</span></span>
              <span><strong>Assessed:</strong> {assessment.assessment_date}</span>
            </div>
          </div>

          <div className="inline-actions">
            <a href={api.getReportPdfUrl(claim_id, resolved)} className="btn btn-secondary btn-sm" download>
              <Download size={14} aria-hidden="true" />
              <span>Download Report PDF</span>
            </a>
            <button type="button" className="btn btn-primary btn-sm" onClick={handlePrepareClaim}>
              <span>Prepare Claim</span>
              <ArrowRight size={15} aria-hidden="true" />
            </button>
          </div>
        </div>

        <div className="claim-summary-grid">
          <div className={`status-banner ${meta.cls}`} role="status">
            <div className="status-icon-box" aria-hidden="true">
              <StatusIcon size={22} />
            </div>
            <div className="stack-sm" style={{ gap: 6 }}>
              <div className="status-kicker">Preliminary Assessment</div>
              <div className="status-headline" style={{ fontSize: '1.2rem', marginBottom: 0 }}>{meta.label}</div>
              <p className="text-sm" style={{ lineHeight: 1.55 }}>{eligibility.summary}</p>
              <div className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                <strong>Uncertainty:</strong>{' '}
                {missingGaps.length > 0
                  ? `${missingGaps.length} detail(s) require confirmation or authorised inspection (no approval percentage claimed).`
                  : 'Final determination requires manufacturer/authorised service inspection.'}
              </div>
            </div>
          </div>

          <div className="card-subtle stack-sm" style={{ justifyContent: 'center' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
              Warranty Window
            </div>
            <div className="inline-actions">
              <strong style={{ fontSize: '1.2rem' }}>{warranty.status}</strong>
              {warranty.is_provisional && <span className="badge badge-warning">Provisional</span>}
            </div>
            {progressPct !== null ? (
              <>
                <div className="timeline-bar" style={{ margin: '4px 0' }}>
                  <div className={`timeline-fill ${warranty.status === 'Expired' ? 'expired' : ''}`} style={{ width: `${progressPct}%` }} />
                </div>
                <div className="text-sm text-muted" style={{ display: 'flex', justifyContent: 'space-between', fontVariantNumeric: 'tabular-nums' }}>
                  <span>{warranty.start_date}</span>
                  <span>{warranty.end_date}</span>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted">Incomplete dates — cannot compute expiry.</p>
            )}
            <div className="inline-actions">
              {warranty.days_remaining != null && (
                <span className="badge badge-success">{warranty.days_remaining} day(s) left</span>
              )}
              {warranty.days_expired != null && (
                <span className="badge badge-error">Expired {warranty.days_expired} day(s) ago</span>
              )}
              {warranty.end_date && (
                <a href={api.getWarrantyIcsUrl(claim_id)} className="btn btn-secondary btn-sm" style={{ minHeight: 30, padding: '3px 9px', fontSize: 12 }} download>
                  <Calendar size={12} aria-hidden="true" />
                  <span>.ics reminder</span>
                </a>
              )}
            </div>
          </div>
        </div>

        {/* Always-visible critical warnings (never hidden inside collapsed accordions!) */}
        {warnings.length > 0 && (
          <div className="alert alert-warning">
            <AlertTriangle size={17} className="alert-icon" aria-hidden="true" />
            <div className="alert-content text-sm">
              <strong>Important notice:</strong> {warnings[0]}
              {warnings.length > 1 && ` (+${warnings.length - 1} more under Investigation Details.)`}
            </div>
          </div>
        )}

        <p className="text-muted text-sm" style={{ lineHeight: 1.5 }}>
          {eligibility.disclaimer}
        </p>
      </section>

      {/* SECTION B — Concise Key Findings */}
      <section className="card stack-sm" aria-label="Key findings">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <h3 className="card-title">Key Findings</h3>
          {keyFindings.length > 4 && (
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowAllFindings((v) => !v)}>
              {showAllFindings ? 'Show fewer' : `Show all (${keyFindings.length})`}
            </button>
          )}
        </div>
        <div className="stack-sm">
          {visibleFindings.map((f, idx) => {
            const Icon = f.icon;
            const badgeCls =
              f.kind === 'verified' ? 'badge-success' :
              f.kind === 'exclusion' ? 'badge-error' :
              f.kind === 'uncertain' ? 'badge-warning' : 'badge-info';
            const badgeText =
              f.kind === 'verified' ? 'Verified' :
              f.kind === 'exclusion' ? 'Exclusion' :
              f.kind === 'uncertain' ? 'Uncertain' : 'Policy';
            return (
              <div key={idx} className="finding-row">
                <Icon size={16} color="var(--text-secondary)" style={{ marginTop: 3, flexShrink: 0 }} aria-hidden="true" />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div className="inline-actions" style={{ gap: 8, marginBottom: 2 }}>
                    <strong className="text-sm">{f.label}</strong>
                    <span className={`badge ${badgeCls}`}>{badgeText}</span>
                  </div>
                  <div className="text-muted text-sm">{f.text}</div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* SECTION C — Missing Documents & Recommended Actions */}
      {hasMissingOrActions && (
        <section className="card stack-md" aria-label="Missing documents and recommended actions">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h3 className="card-title">Missing Documents &amp; Recommended Actions</h3>
              <p className="card-subtitle">Prepare these items before contacting the manufacturer or service centre.</p>
            </div>
            {completeness_total > 0 && (
              <span className="badge badge-dark">{completeness_completed}/{completeness_total} ready</span>
            )}
          </div>

          {evidence_checklist.length > 0 && (
            <div className="stack-sm">
              {evidence_checklist.map((item) => {
                const isLockedVerified = item.status === 'available' && (item.source_type === 'invoice' || item.source_type === 'research');
                const isChecked = item.status === 'available' || item.status === 'user_confirmed';
                return (
                  <div
                    key={item.id}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      justifyContent: 'space-between',
                      gap: 12,
                      padding: '11px 14px',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-md)',
                      background: isChecked ? 'var(--success-bg)' : 'var(--surface-subtle)',
                    }}
                  >
                    <label style={{ display: 'flex', gap: 10, alignItems: 'flex-start', cursor: isLockedVerified ? 'default' : 'pointer', flex: 1 }}>
                      <input
                        type="checkbox"
                        checked={isChecked}
                        disabled={isLockedVerified || loading.checklist}
                        onChange={(e) => toggleChecklist(item.id, e.target.checked)}
                        style={{ marginTop: 4, width: 16, height: 16 }}
                      />
                      <div>
                        <div style={{ fontWeight: 600, fontSize: 13.5 }}>{item.label}</div>
                        <div className="text-muted text-sm">{item.why_it_matters}</div>
                      </div>
                    </label>
                    <span className={`badge ${item.status === 'available' ? 'badge-success' : item.status === 'user_confirmed' ? 'badge-dark' : item.status === 'uncertain' ? 'badge-warning' : 'badge-neutral'}`}>
                      {item.status === 'available' ? `Verified` : item.status === 'user_confirmed' ? 'Confirmed' : item.status}
                    </span>
                  </div>
                );
              })}
            </div>
          )}

          {next_steps.length > 0 && (
            <div>
              <div className="inline-actions" style={{ marginBottom: 8 }}>
                <CheckSquare size={16} color="var(--success)" aria-hidden="true" />
                <strong className="text-sm">Recommended Next Steps</strong>
              </div>
              <ol style={{ paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.9rem' }}>
                {next_steps.map((stepText, idx) => <li key={idx}>{stepText}</li>)}
              </ol>
            </div>
          )}

          {support_channels.length > 0 && (
            <div className="stack-sm">
              <div className="inline-actions">
                <Headphones size={16} color="var(--text-secondary)" aria-hidden="true" />
                <strong className="text-sm">Support Channels Found</strong>
              </div>
              <div className="sources-grid">
                {support_channels.map((ch) => {
                  const cleanTitle = formatSourceTitle(ch.label, ch.url, ch.domain);
                  const cleanDomain = getCleanDomain(ch.url, ch.domain);
                  const safeUrl = getSafeSourceHref(ch.url);
                  return (
                    <div key={ch.url} className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: 13.5 }}>{cleanTitle}</div>
                        <div className="text-muted text-sm">{cleanDomain}</div>
                      </div>
                      {safeUrl && (
                        <a href={safeUrl} target="_blank" rel="noopener noreferrer" className="btn btn-secondary btn-sm">
                          Visit Support <ExternalLink size={13} aria-hidden="true" />
                        </a>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      )}

      {/* SECTION D — Evidence Workspace (Accordions collapsed by default) */}
      {accordionGroups.length > 0 && (
        <section className="stack-sm" aria-label="Evidence workspace">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h3 className="section-heading" style={{ marginBottom: 2 }}>Evidence Workspace</h3>
              <p className="text-muted text-sm">Verified facts, AI interpretation, and investigation details — expand only what you need.</p>
            </div>
            <div className="inline-actions">
              <button type="button" className="btn btn-secondary btn-sm" onClick={expandAll}>Expand All</button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={collapseAll}>Collapse All</button>
            </div>
          </div>
          <div className="ev-accordion-list">
            {accordionGroups.map((g) => (
              <AccordionItem
                key={g.id}
                id={g.id}
                title={g.title}
                icon={g.icon}
                count={g.count}
                badgeLabel={g.badgeLabel}
                badgeClass={g.badgeClass}
                isOpen={Boolean(openAccordions[g.id])}
                onToggle={() => toggleAccordion(g.id)}
              >
                {g.body}
              </AccordionItem>
            ))}
          </div>
        </section>
      )}

      {/* SECTION E — Consolidated Research Summary + Expandable Source List */}
      <section className="card stack-md" aria-label="Consolidated research summary and sources">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <h3 className="card-title">Consolidated Research Summary</h3>
            <p className="card-subtitle">
              {uniqueSources.length > 0
                ? `${uniqueSources.length} unique source(s) reviewed (${uniqueSources.filter((s) => s.is_official && !s.is_demo).length} official manufacturer domain(s)).`
                : 'No external policy sources were retrieved for this claim.'}
            </p>
          </div>
          {uniqueSources.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              aria-expanded={showAllSources}
              onClick={() => setShowAllSources((v) => !v)}
            >
              {showAllSources ? <ChevronUp size={14} aria-hidden="true" /> : <ChevronDown size={14} aria-hidden="true" />}
              <span>{showAllSources ? 'Hide sources' : `View all sources (${uniqueSources.length})`}</span>
            </button>
          )}
        </div>

        <div className="card-subtle stack-sm">
          <p className="text-sm" style={{ lineHeight: 1.6 }}>
            {uniqueSources.length > 0
              ? `Findings across ${uniqueSources.length} retrieved page(s) were cross-checked for regional applicability and standard vs. extended warranty terms. ${warranty.status === 'Active' ? 'The deterministic warranty window appears active.' : warranty.status === 'Expired' ? 'The deterministic warranty window appears expired.' : 'The exact warranty end date remains unverified.'}`
              : 'Insufficient official web evidence was retrieved. Add missing product/model details or check official manufacturer support manually.'}
          </p>
          {warnings.length > 0 && (
            <div className="text-sm text-muted">
              <strong>Contradictions / limits noted:</strong> {warnings.slice(0, 2).join(' ')}
            </div>
          )}
        </div>

        {showAllSources && uniqueSources.length > 0 && (
          <div className="fade-in">
            <CollapsibleSourceList sources={uniqueSources} />
          </div>
        )}
      </section>

      {/* SECTION F — Existing Report & Claim Actions */}
      <section className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <button type="button" className="btn btn-secondary" onClick={() => setStep(3)}>
          <ArrowLeft size={16} aria-hidden="true" />
          <span>Edit Issue Details</span>
        </button>
        <div className="inline-actions">
          <a href={api.getReportPdfUrl(claim_id, resolved)} className="btn btn-secondary" download>
            <Download size={16} aria-hidden="true" />
            <span>Download Warranty Claim Report PDF</span>
          </a>
          <button type="button" className="btn btn-primary btn-lg" onClick={handlePrepareClaim}>
            <span>Prepare Claim Documents</span>
            <ArrowRight size={17} aria-hidden="true" />
          </button>
        </div>
      </section>
    </div>
  );
}
