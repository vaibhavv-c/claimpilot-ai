import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Clock,
  FileCheck2,
  FilePlus2,
  FolderOpen,
  Package,
  Plus,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useDocumentMeta } from '../hooks/useDocumentMeta';
import { api } from '../services/api';

const SEGMENT_COLORS = {
  active: 'var(--success)',
  expiring_soon: 'var(--warning)',
  expired: 'var(--error)',
  unknown: 'var(--chart-6)',
};

function formatStatus(st) {
  return String(st || '').replaceAll('_', ' ');
}

function WarrantyDonutChart({ segments, total }) {
  if (!total || total <= 0) return null;
  const r = 46;
  const circumference = 2 * Math.PI * r;
  let offsetAcc = 0;

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 20, flexWrap: 'wrap' }}>
      <svg
        width={126}
        height={126}
        viewBox="0 0 126 126"
        role="img"
        aria-label={`Warranty status distribution across ${total} products`}
        style={{ flexShrink: 0 }}
      >
        <circle cx={63} cy={63} r={r} fill="none" stroke="var(--surface-subtle)" strokeWidth={16} />
        {segments
          .filter((s) => s.count > 0)
          .map((seg) => {
            const pct = seg.count / total;
            const dash = pct * circumference;
            const dashOffset = -offsetAcc;
            offsetAcc += dash;
            return (
              <circle
                key={seg.key}
                cx={63}
                cy={63}
                r={r}
                fill="none"
                stroke={SEGMENT_COLORS[seg.key] || 'var(--chart-1)'}
                strokeWidth={16}
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={dashOffset}
                transform="rotate(-90 63 63)"
              >
                <title>{`${seg.name}: ${seg.count} (${Math.round(pct * 100)}%)`}</title>
              </circle>
            );
          })}
        <text x={63} y={59} textAnchor="middle" fill="var(--text)" fontSize={20} fontWeight={800}>
          {total}
        </text>
        <text x={63} y={76} textAnchor="middle" fill="var(--text-muted)" fontSize={10.5} fontWeight={600}>
          Products
        </text>
      </svg>

      <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 8, flex: 1, minWidth: 160 }}>
        {segments.map((seg) => {
          const pct = total > 0 ? Math.round((seg.count / total) * 100) : 0;
          return (
            <li key={seg.key} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.86rem', gap: 10 }}>
              <span className="inline-actions" style={{ gap: 8 }}>
                <span
                  aria-hidden="true"
                  style={{ width: 10, height: 10, borderRadius: 999, background: SEGMENT_COLORS[seg.key] || 'var(--chart-1)', flexShrink: 0 }}
                />
                <span>{seg.name}</span>
              </span>
              <strong style={{ fontVariantNumeric: 'tabular-nums' }}>
                {seg.count} <span className="text-muted" style={{ fontWeight: 500 }}>({pct}%)</span>
              </strong>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function UserDashboardPage() {
  useDocumentMeta({ title: 'Overview', noindex: true });
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [expiringWindow, setExpiringWindow] = useState(90);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadSummary = useCallback((days) => {
    setLoading(true);
    api
      .getDashboardSummary(days)
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadSummary(expiringWindow);
  }, [expiringWindow, loadSummary]);

  if (loading && !data) {
    return (
      <div className="stack-md">
        <div className="stats-grid">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="skeleton" style={{ height: 84 }} />
          ))}
        </div>
        <div className="workspace-grid">
          <div className="skeleton" style={{ height: 210 }} />
          <div className="skeleton" style={{ height: 210 }} />
        </div>
      </div>
    );
  }

  if (error) {
    return <div className="alert alert-error" role="alert"><AlertTriangle size={18} className="alert-icon" /><div>{error}</div></div>;
  }

  const c = data?.counts || {};
  const maxCat = Math.max(1, ...(data?.category_distribution || []).map((x) => x.count));
  const maxSt = Math.max(1, ...(data?.claim_status_distribution || []).map((x) => x.count));
  const hasProducts = (c.total_products ?? 0) > 0;
  const hasClaims = (c.total_claims ?? 0) > 0;

  return (
    <div className="stack-md fade-in">
      {/* Header + Primary User Actions (Category F) */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h2 style={{ fontSize: 'var(--text-page)', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>
            {user?.full_name ? `Welcome, ${user.full_name.split(' ')[0]}` : 'Overview'}
          </h2>
          <p className="text-muted text-sm">Products, warranty intelligence, and claim readiness at a glance.</p>
        </div>

        <div className="inline-actions" style={{ gap: 8 }}>
          <Link to="/products/new" className="btn btn-secondary btn-sm"><Plus size={15} /> Add Product</Link>
          <Link to="/vault" className="btn btn-secondary btn-sm"><UploadCloud size={15} /> Upload Invoice</Link>
          <Link to="/claims/new" className="btn btn-primary btn-sm"><FilePlus2 size={15} /> Generate Claim</Link>
        </div>
      </div>

      {/* Category A — Product Overview */}
      <div className="stats-grid">
        <Link to="/products" className="stat-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Registered Products</span>
            <Package size={15} color="var(--text-muted)" aria-hidden="true" />
          </div>
          <span className="stat-value">{c.total_products ?? 0}</span>
        </Link>
        <Link to="/products" className="stat-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Active Warranties</span>
            <ShieldCheck size={15} color="var(--success)" aria-hidden="true" />
          </div>
          <span className="stat-value" style={{ color: 'var(--success)' }}>{c.active_warranties ?? 0}</span>
        </Link>
        <Link to="/products" className="stat-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Expired Warranties</span>
            <Clock size={15} color="var(--error)" aria-hidden="true" />
          </div>
          <span className="stat-value" style={{ color: 'var(--error)' }}>{c.expired_warranties ?? 0}</span>
        </Link>
        <Link to="/products" className="stat-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">Unverified Warranties</span>
            <AlertTriangle size={15} color="var(--warning)" aria-hidden="true" />
          </div>
          <span className="stat-value" style={{ color: 'var(--warning)' }}>{c.unverified_warranties ?? 0}</span>
        </Link>
      </div>

      {!hasProducts && !hasClaims ? (
        <div className="card" style={{ textAlign: 'center', padding: 'var(--space-6) var(--space-3)' }}>
          <Package size={30} color="var(--text-muted)" style={{ margin: '0 auto 10px' }} aria-hidden="true" />
          <h3 className="card-title">Register your first product</h3>
          <p className="text-muted text-sm mt-2">Upload an invoice once to track warranties, view analytics, and launch claims anytime.</p>
          <div className="inline-actions mt-3" style={{ justifyContent: 'center' }}>
            <Link to="/products/new" className="btn btn-primary btn-sm">Add Product</Link>
            <Link to="/claims/new" className="btn btn-secondary btn-sm">Generate Claim</Link>
          </div>
        </div>
      ) : (
        <>
          {/* Category B — Warranty Intelligence (Charts + Configurable Expiring Window) */}
          <div className="workspace-grid">
            <section className="card stack-sm">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                <h3 className="card-title">Warranty Status Distribution</h3>
                <select
                  className="select"
                  style={{ width: 'auto', minHeight: 32, padding: '4px 10px', fontSize: '0.8rem' }}
                  aria-label="Expiring soon threshold"
                  value={expiringWindow}
                  onChange={(e) => setExpiringWindow(Number(e.target.value))}
                >
                  <option value={30}>Expiring ≤ 30 days</option>
                  <option value={60}>Expiring ≤ 60 days</option>
                  <option value={90}>Expiring ≤ 90 days</option>
                </select>
              </div>
              {hasProducts ? (
                <WarrantyDonutChart segments={data?.warranty_distribution || []} total={c.total_products ?? 0} />
              ) : (
                <p className="text-muted text-sm">Add products to view warranty status distribution.</p>
              )}
            </section>

            <section className="card stack-sm">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3 className="card-title">Upcoming Expirations (≤ {expiringWindow}d)</h3>
                <Link to="/reminders" className="text-sm" style={{ color: 'var(--accent-secondary-text)', fontWeight: 600 }}>Reminders</Link>
              </div>
              {data?.expiring_products?.length > 0 ? (
                <div className="stack-sm">
                  {data.expiring_products.map((p) => {
                    const urgencyPct = Math.max(8, Math.min(100, Math.round((1 - p.days_remaining / expiringWindow) * 100)));
                    return (
                      <Link key={p.id} to={`/products/${p.id}`} className="card-subtle" style={{ textDecoration: 'none', display: 'flex', flexDirection: 'column', gap: 6 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                          <strong className="text-sm">{p.product_name}</strong>
                          <span className={`badge ${p.days_remaining <= 14 ? 'badge-error' : 'badge-warning'}`} style={{ fontVariantNumeric: 'tabular-nums' }}>
                            {p.days_remaining}d left
                          </span>
                        </div>
                        <div className="bar-track" style={{ height: 6 }}>
                          <div className="bar-fill" style={{ width: `${urgencyPct}%`, background: p.days_remaining <= 14 ? 'var(--error)' : 'var(--warning)' }} />
                        </div>
                        <div className="text-muted" style={{ fontSize: '0.76rem', fontVariantNumeric: 'tabular-nums' }}>
                          Expires {p.warranty_expiry_date}
                        </div>
                      </Link>
                    );
                  })}
                </div>
              ) : (
                <p className="text-muted text-sm">No products expiring within {expiringWindow} days.</p>
              )}
            </section>
          </div>

          {/* Category C — Claim Overview */}
          <section className="card stack-md">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <div>
                <h3 className="card-title">Claim Overview</h3>
                <p className="card-subtitle">Status reflects recorded workflow stages (AI assessments are not official approvals).</p>
              </div>
              <div className="inline-actions">
                <Link to="/products" className="btn btn-secondary btn-sm">View Products</Link>
                <Link to="/claims" className="btn btn-secondary btn-sm">View Claim History</Link>
              </div>
            </div>

            <div className="stats-grid">
              <div className="card-subtle">
                <div className="stat-label">Total Claims</div>
                <div className="stat-value" style={{ fontSize: '1.45rem' }}>{c.total_claims ?? 0}</div>
              </div>
              <div className="card-subtle">
                <div className="stat-label">Draft Claims</div>
                <div className="stat-value" style={{ fontSize: '1.45rem' }}>{c.draft_claims ?? 0}</div>
              </div>
              <div className="card-subtle">
                <div className="stat-label">Completed Investigations</div>
                <div className="stat-value" style={{ fontSize: '1.45rem' }}>{c.completed_investigations ?? 0}</div>
              </div>
              <div className="card-subtle">
                <div className="stat-label">Needs More Info</div>
                <div className="stat-value" style={{ fontSize: '1.45rem', color: 'var(--warning)' }}>{c.evidence_required_claims ?? 0}</div>
              </div>
              <div className="card-subtle">
                <div className="stat-label">Reports Generated</div>
                <div className="stat-value" style={{ fontSize: '1.45rem' }}>{c.reports_generated ?? 0}</div>
              </div>
            </div>

            {(data?.category_distribution?.length > 0 || data?.claim_status_distribution?.length > 0) && (
              <div className="workspace-grid">
                {data.category_distribution.length > 0 && (
                  <div className="stack-sm">
                    <strong className="text-sm">Product Categories</strong>
                    {data.category_distribution.map((row) => (
                      <div key={row.name} className="bar-row">
                        <div className="bar-meta"><span>{row.name}</span><strong style={{ fontVariantNumeric: 'tabular-nums' }}>{row.count}</strong></div>
                        <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.round((row.count / maxCat) * 100)}%`, background: 'var(--chart-1)' }} /></div>
                      </div>
                    ))}
                  </div>
                )}
                {data.claim_status_distribution.length > 0 && (
                  <div className="stack-sm">
                    <strong className="text-sm">Claim Status Breakdown</strong>
                    {data.claim_status_distribution.map((row) => (
                      <div key={row.name} className="bar-row">
                        <div className="bar-meta"><span>{formatStatus(row.name)}</span><strong style={{ fontVariantNumeric: 'tabular-nums' }}>{row.count}</strong></div>
                        <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.round((row.count / maxSt) * 100)}%`, background: 'var(--chart-2)' }} /></div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* Category D (Attention) & Category E (Recent Activity) */}
          <div className="workspace-grid">
            <section className="card stack-sm">
              <div className="inline-actions"><Sparkles size={16} color="var(--accent-secondary)" aria-hidden="true" /><h3 className="card-title">Products Requiring Attention</h3></div>
              {data?.recommendations?.length > 0 ? (
                data.recommendations.map((rec, i) => (
                  <Link key={i} to={rec.target} className="card-subtle card-hover" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, textDecoration: 'none' }}>
                    <div style={{ minWidth: 0 }}>
                      <strong className="text-sm">{rec.title}</strong>
                      <div className="text-muted" style={{ fontSize: '0.8rem' }}>{rec.detail}</div>
                    </div>
                    <ArrowRight size={15} color="var(--text-muted)" style={{ flexShrink: 0 }} aria-hidden="true" />
                  </Link>
                ))
              ) : (
                <p className="text-muted text-sm">Nothing urgent right now.</p>
              )}
            </section>

            <section className="card stack-sm">
              <div className="inline-actions"><Activity size={16} color="var(--text-secondary)" aria-hidden="true" /><h3 className="card-title">Recent Activity</h3></div>
              {data?.recent_activity?.length > 0 ? (
                data.recent_activity.map((ev, i) => (
                  <Link key={i} to={ev.target} className="card-subtle" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, textDecoration: 'none' }}>
                    <div className="inline-actions" style={{ gap: 10, minWidth: 0 }}>
                      {ev.type === 'document_uploaded' ? <FolderOpen size={15} color="var(--text-muted)" /> : ev.type === 'product_added' ? <Package size={15} color="var(--text-muted)" /> : <FileCheck2 size={15} color="var(--text-muted)" />}
                      <div style={{ minWidth: 0 }}>
                        <div className="text-sm" style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ev.title}</div>
                        <div className="text-muted" style={{ fontSize: '0.76rem' }}>{ev.detail}</div>
                      </div>
                    </div>
                    <span className="text-muted font-mono" style={{ fontSize: '0.72rem', flexShrink: 0 }}>{ev.timestamp.slice(0, 10)}</span>
                  </Link>
                ))
              ) : (
                <p className="text-muted text-sm">No activity recorded yet.</p>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
