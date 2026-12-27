import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Download, FilePlus2, Trash2, UploadCloud, Wrench } from 'lucide-react';
import { ConfirmModal } from '../components/common/ConfirmModal';
import { IssueTextarea } from '../components/common/IssueTextarea';
import { api } from '../services/api';

export function ProductPassportPage() {
  const { productId } = useParams();
  const navigate = useNavigate();
  const [passport, setPassport] = useState(null);
  const [tab, setTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [showDelete, setShowDelete] = useState(false);
  const [serviceForm, setServiceForm] = useState({ service_date: '', provider_name: '', summary: '', cost: '' });

  const load = useCallback(() => {
    setLoading(true);
    api
      .getProductPassport(productId)
      .then(setPassport)
      .finally(() => setLoading(false));
  }, [productId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleStartClaim = () => {
    navigate(`/claims/new?productId=${encodeURIComponent(productId)}`);
  };

  const handleUploadDoc = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await api.uploadDocument(file, { productId, documentType: 'warranty_certificate' });
    load();
  };

  const handleAddService = async (e) => {
    e.preventDefault();
    await api.addServiceRecord(productId, {
      ...serviceForm,
      cost: serviceForm.cost !== '' ? Number(serviceForm.cost) : null,
    });
    setServiceForm({ service_date: '', provider_name: '', summary: '', cost: '' });
    load();
  };

  const handleDelete = async () => {
    await api.deleteProduct(productId);
    navigate('/products');
  };

  if (loading || !passport) {
    return <div className="card loading-card"><div className="spinner" /></div>;
  }

  const { product, documents, claims, service_records, timeline } = passport;

  return (
    <div className="stack-lg fade-in">
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 14 }}>
        <div>
          <div className="inline-actions">
            <h2 style={{ fontSize: 22, fontWeight: 800 }}>{product.product_name}</h2>
            <span className={`badge ${product.warranty_status === 'Active' ? 'badge-success' : product.warranty_status === 'Expired' ? 'badge-error' : 'badge-warning'}`}>
              Warranty: {product.warranty_status}
            </span>
          </div>
          <p className="text-muted text-sm mt-2">
            {[product.brand, product.model_number, product.category].filter(Boolean).join(' · ') || 'Product passport'}
          </p>
        </div>

        <div className="inline-actions">
          <button type="button" className="btn btn-primary btn-sm" onClick={handleStartClaim}>
            <FilePlus2 size={15} /> <span>Start Claim (Reuse Invoice)</span>
          </button>
          <label className="btn btn-secondary btn-sm" style={{ cursor: 'pointer' }}>
            <UploadCloud size={15} /> <span>Upload Doc</span>
            <input type="file" accept=".pdf,.jpg,.jpeg,.png" hidden onChange={handleUploadDoc} />
          </label>
          <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => setShowDelete(true)}>
            <Trash2 size={15} /> <span>Delete</span>
          </button>
        </div>
      </div>

      <div className="tabs">
        {['overview', 'warranty', 'documents', 'history'].map((t) => (
          <button key={t} type="button" className={`tab-btn ${tab === t ? 'active' : ''}`} onClick={() => setTab(t)}>
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <div className="card kv-grid">
          <div className="kv-item"><strong>Brand / Manufacturer</strong>{product.manufacturer || product.brand || 'Not specified'}</div>
          <div className="kv-item"><strong>Model Number</strong>{product.model_number || 'Not specified'}</div>
          <div className="kv-item"><strong>Serial Number (masked)</strong>{product.serial_masked || 'Not provided'}</div>
          <div className="kv-item"><strong>Purchase Date</strong>{product.purchase_date || 'Unknown'}</div>
          <div className="kv-item"><strong>Purchase Price</strong>{product.purchase_price != null ? `${product.currency} ${product.purchase_price}` : 'Not recorded'}</div>
          <div className="kv-item"><strong>Seller</strong>{product.seller_name || 'Not recorded'}</div>
          <div className="kv-item"><strong>Invoice Number</strong>{product.invoice_number || 'Not recorded'}</div>
          <div className="kv-item"><strong>Extended Warranty</strong>{product.extended_warranty_details || 'None recorded'}</div>
        </div>
      )}

      {tab === 'warranty' && (
        <div className="card stack-sm">
          <h3 className="card-title">Warranty Details</h3>
          <div className="kv-grid">
            <div className="kv-item"><strong>Status</strong>{product.warranty_status}</div>
            <div className="kv-item"><strong>Provider</strong>{product.warranty_provider || product.brand || 'Unverified'}</div>
            <div className="kv-item"><strong>Start Date</strong>{product.warranty_start_date || 'Unknown'}</div>
            <div className="kv-item"><strong>Expiry Date</strong>{product.warranty_expiry_date || 'Unknown'}</div>
            <div className="kv-item"><strong>Duration</strong>{product.warranty_duration_months ? `${product.warranty_duration_months} months` : 'Unknown'}</div>
            <div className="kv-item"><strong>Verification</strong>{product.warranty_verification_status}</div>
          </div>
          {product.days_remaining != null && <span className="badge badge-success" style={{ alignSelf: 'flex-start' }}>{product.days_remaining} day(s) remaining</span>}
          {product.days_expired != null && <span className="badge badge-error" style={{ alignSelf: 'flex-start' }}>Expired {product.days_expired} day(s) ago</span>}
        </div>
      )}

      {tab === 'documents' && (
        <div className="card stack-sm">
          <h3 className="card-title">Attached Documents ({documents.length})</h3>
          {documents.length === 0 ? (
            <p className="text-muted text-sm">No documents uploaded for this product yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Document</th><th>Type</th><th>Size</th><th>Action</th></tr></thead>
                <tbody>
                  {documents.map((d) => (
                    <tr key={d.id}>
                      <td>{d.display_name}</td>
                      <td><span className="badge badge-neutral">{d.document_type.replaceAll('_', ' ')}</span></td>
                      <td>{(d.file_size / 1024).toFixed(1)} KB</td>
                      <td>
                        <a href={api.getDocumentDownloadUrl(d.id)} className="btn btn-secondary btn-sm">
                          <Download size={13} /> Download
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'history' && (
        <div className="workspace-grid">
          <div className="card stack-sm">
            <h3 className="card-title">Chronological Product History</h3>
            {timeline.map((ev, i) => (
              <div key={i} className="card-subtle">
                <div className="text-sm text-muted font-mono">{ev.date} · {ev.type}</div>
                <strong className="text-sm">{ev.title}</strong>
                <div className="text-sm text-muted">{ev.detail}</div>
              </div>
            ))}
            {claims.length > 0 && (
              <div className="mt-2 stack-sm">
                <strong className="text-sm">Linked Claims</strong>
                {claims.map((c) => (
                  <Link key={c.id} to={`/claims/${c.id}`} className="btn btn-secondary btn-sm" style={{ justifyContent: 'space-between' }}>
                    <span className="font-mono">{c.claim_reference}</span>
                    <span>{c.claim_status.replaceAll('_', ' ')}</span>
                  </Link>
                ))}
              </div>
            )}
          </div>

          <form className="card stack-sm" onSubmit={handleAddService}>
            <div className="inline-actions"><Wrench size={17} /><h3 className="card-title">Add Service Record ({service_records.length})</h3></div>
            <label className="field"><span className="field-label">Service date *</span><input type="date" className="input" required value={serviceForm.service_date} onChange={(e) => setServiceForm((p) => ({ ...p, service_date: e.target.value }))} /></label>
            <label className="field"><span className="field-label">Provider / Service centre</span><input className="input" value={serviceForm.provider_name} onChange={(e) => setServiceForm((p) => ({ ...p, provider_name: e.target.value }))} /></label>
            <div className="field">
              <label htmlFor="passport-service-summary" className="field-label">Summary *</label>
              <IssueTextarea
                id="passport-service-summary"
                rows={3}
                maxLength={1500}
                required
                value={serviceForm.summary}
                onChange={(e) => setServiceForm((p) => ({ ...p, summary: e.target.value }))}
                placeholder="Describe diagnostics, parts replaced, or job-sheet notes..."
              />
            </div>
            <label className="field"><span className="field-label">Cost (INR, optional)</span><input type="number" min="0" step="0.01" className="input" value={serviceForm.cost} onChange={(e) => setServiceForm((p) => ({ ...p, cost: e.target.value }))} /></label>
            <button type="submit" className="btn btn-primary btn-sm" style={{ alignSelf: 'flex-start' }}>Save Service Record</button>
          </form>
        </div>
      )}

      <ConfirmModal
        open={showDelete}
        title="Delete product passport?"
        message="This removes the product and its service records and reminders. Existing linked claims will be preserved without a product link."
        confirmLabel="Delete Product"
        onConfirm={handleDelete}
        onCancel={() => setShowDelete(false)}
      />
    </div>
  );
}
