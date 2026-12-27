import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ClipboardList, FilePlus2, Search } from 'lucide-react';
import { PaginationBar } from '../components/common/PaginationBar';
import { api } from '../services/api';

const PAGE_SIZE = 15;

const STATUS_LIST = [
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

export function ClaimsListPage() {
  const [pageData, setPageData] = useState({ items: [], page: 1, page_size: PAGE_SIZE, total_items: 0, total_pages: 0 });
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setPage(1);
  }, [search, status]);

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true);
      api
        .listPersistentClaims({ search, status, page, page_size: PAGE_SIZE })
        .then((res) => {
          if (Array.isArray(res)) {
            setPageData({ items: res, page: 1, page_size: PAGE_SIZE, total_items: res.length, total_pages: 1 });
          } else {
            setPageData(res);
          }
        })
        .finally(() => setLoading(false));
    }, 180);
    return () => clearTimeout(t);
  }, [search, status, page]);

  const claims = pageData.items || [];

  return (
    <div className="stack-md fade-in">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h2 style={{ fontSize: 'var(--text-page)', fontWeight: 700 }}>My Claims</h2>
          <p className="text-muted text-sm">Track investigations, drafts, submissions, and resolutions.</p>
        </div>
        <Link to="/claims/new" className="btn btn-primary btn-sm">
          <FilePlus2 size={15} /> <span>Start new claim</span>
        </Link>
      </div>

      <div className="card" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ position: 'relative', flex: '1 1 220px' }}>
          <Search size={16} style={{ position: 'absolute', left: 11, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} aria-hidden="true" />
          <input className="input" style={{ paddingLeft: 36 }} placeholder="Search claim ref, product, or issue..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="select" style={{ width: 230 }} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All lifecycle statuses</option>
          {STATUS_LIST.map((s) => <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>)}
        </select>
      </div>

      {loading ? (
        <div className="card loading-card"><div className="spinner" /></div>
      ) : claims.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 36 }}>
          <ClipboardList size={36} color="var(--text-muted)" style={{ margin: '0 auto 10px' }} aria-hidden="true" />
          <p className="text-muted text-sm">No claims found.</p>
          <Link to="/claims/new" className="btn btn-primary mt-3">Start a new claim</Link>
        </div>
      ) : (
        <div className="card stack-sm">
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Reference</th><th>Product</th><th>Status</th><th>Warranty</th><th>Eligibility</th><th>Action</th></tr></thead>
              <tbody>
                {claims.map((c) => (
                  <tr key={c.id}>
                    <td className="font-mono">{c.claim_reference}</td>
                    <td><strong>{c.product_name}</strong><div className="text-muted text-sm">{(c.issue_description || '').slice(0, 65)}</div></td>
                    <td><span className="badge badge-neutral">{c.claim_status.replaceAll('_', ' ')}</span></td>
                    <td><span className={`badge ${c.warranty_status === 'Active' ? 'badge-success' : c.warranty_status === 'Expired' ? 'badge-error' : 'badge-warning'}`}>{c.warranty_status}</span></td>
                    <td className="text-sm">{c.preliminary_eligibility.replaceAll('_', ' ')}</td>
                    <td><Link to={`/claims/${c.id}`} className="btn btn-secondary btn-sm">Open</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationBar
            page={pageData.page}
            pageSize={pageData.page_size}
            totalItems={pageData.total_items}
            totalPages={pageData.total_pages}
            label="claims"
            onPageChange={setPage}
          />
        </div>
      )}
    </div>
  );
}
