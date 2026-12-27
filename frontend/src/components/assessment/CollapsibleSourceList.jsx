import { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink } from 'lucide-react';
import { formatSourceTitle, getCleanDomain, getSafeSourceHref } from '../../utils/sourceFormat';

/**
 * Collapsible retrieved research source cards.
 * - ALL cards collapsed by default (clean title, domain, status, Open Source, Expand/Collapse).
 * - Clicking Open Source NEVER toggles the card.
 * - Expanded state reveals ALL original available evidence without deleting or shortening anything.
 */
export function CollapsibleSourceList({ sources = [], emptyMessage = 'No retrieved sources recorded.' }) {
  const [openMap, setOpenMap] = useState({});

  if (!sources || sources.length === 0) {
    return <p className="text-muted text-sm">{emptyMessage}</p>;
  }

  const toggle = (key) => {
    setOpenMap((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const expandAll = () => {
    const next = {};
    sources.forEach((s, idx) => {
      next[s.source_id || `src-${idx}`] = true;
    });
    setOpenMap(next);
  };

  const collapseAll = () => setOpenMap({});

  const anyOpen = sources.some((s, idx) => Boolean(openMap[s.source_id || `src-${idx}`]));

  return (
    <div className="stack-sm">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <span className="text-sm text-muted" style={{ fontWeight: 600 }}>
          {sources.length} retrieved source(s) · Click a row to view details
        </span>
        <div className="inline-actions" style={{ gap: 6 }}>
          <button type="button" className="btn btn-secondary btn-sm" onClick={expandAll}>
            Expand All
          </button>
          {anyOpen && (
            <button type="button" className="btn btn-secondary btn-sm" onClick={collapseAll}>
              Collapse All
            </button>
          )}
        </div>
      </div>

      <div className="stack-sm">
        {sources.map((src, idx) => {
          const key = src.source_id || `src-${idx}`;
          const isOpen = Boolean(openMap[key]);
          const domain = getCleanDomain(src.url, src.domain);
          const title = formatSourceTitle(src.title, src.url, domain);
          const safeHref = getSafeSourceHref(src.url);
          const rawSnippet = src.relevant_finding || src.summary || src.excerpt || '';
          const retrievedDate = src.retrieval_date || src.retrieved_at || '';
          const status = src.verification_status || (src.is_official ? 'Official source' : 'Secondary source');
          const statusCls = src.is_demo
            ? 'badge-warning'
            : String(status).toLowerCase().includes('relevant evidence')
              ? 'badge-success'
              : String(status).toLowerCase().includes('official')
                ? 'badge-warning'
                : 'badge-neutral';

          return (
            <article key={key} className="src-row" style={{ gap: isOpen ? 10 : 0 }}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ flex: 1, minWidth: 200 }}>
                  <div className="inline-actions" style={{ gap: 8, flexWrap: 'wrap', marginBottom: 3 }}>
                    <span className="source-id">[{src.citation_index || idx + 1}]</span>
                    <span style={{ fontWeight: 700, fontSize: '0.94rem', color: 'var(--text)' }}>{title}</span>
                  </div>
                  <div className="inline-actions" style={{ gap: 8, flexWrap: 'wrap' }}>
                    <span className="text-muted text-sm">{domain || 'Unknown domain'}</span>
                    <span className={`badge ${statusCls}`}>{status}</span>
                  </div>
                </div>

                <div className="inline-actions" style={{ gap: 6 }}>
                  {safeHref && (
                    <a
                      href={safeHref}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn btn-secondary btn-sm"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <span>Open Source</span>
                      <ExternalLink size={13} aria-hidden="true" />
                    </a>
                  )}
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    aria-expanded={isOpen}
                    onClick={() => toggle(key)}
                  >
                    {isOpen ? <ChevronUp size={14} aria-hidden="true" /> : <ChevronDown size={14} aria-hidden="true" />}
                    <span>{isOpen ? 'Collapse' : 'Expand'}</span>
                  </button>
                </div>
              </div>

              {isOpen && (
                <div className="src-row-details fade-in">
                  {rawSnippet && (
                    <div>
                      <div className="text-sm text-muted" style={{ fontWeight: 600, marginBottom: 4 }}>Retrieved snippet</div>
                      <p className="text-sm" style={{ lineHeight: 1.6, color: 'var(--text)', whiteSpace: 'pre-wrap' }}>
                        {rawSnippet}
                      </p>
                    </div>
                  )}
                  {src.source_limitation && (
                    <p className="text-sm" style={{ color: 'var(--warning-text)', fontStyle: 'italic' }}>
                      {src.source_limitation}
                    </p>
                  )}
                  <div className="text-sm text-muted" style={{ wordBreak: 'break-all' }}>
                    <strong>Source ID:</strong> {src.source_id || key}
                    {src.applicable_region || src.region ? ` · Region: ${src.applicable_region || src.region}` : ''}
                    {src.policy_type || src.source_type ? ` · Type: ${src.policy_type || src.source_type}` : ''}
                    {retrievedDate ? ` · Retrieved: ${retrievedDate}` : ''}
                  </div>
                  {safeHref && (
                    <div className="text-sm text-muted" style={{ wordBreak: 'break-all' }}>
                      <strong>URL:</strong>{' '}
                      <a href={safeHref} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'underline', color: 'var(--accent-secondary-text)' }}>
                        {safeHref}
                      </a>
                    </div>
                  )}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}
