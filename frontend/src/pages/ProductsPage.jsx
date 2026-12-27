import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ChevronDown,
  Loader2,
  Package,
  Plus,
  Search,
  UploadCloud,
} from 'lucide-react';
import { PaginationBar } from '../components/common/PaginationBar';
import { IssueTextarea } from '../components/common/IssueTextarea';
import { api } from '../services/api';

const PAGE_SIZE = 12;

const EMPTY_FORM = {
  product_name: '',
  brand: '',
  manufacturer: '',
  model_number: '',
  serial_number: '',
  category: '',
  purchase_date: '',
  purchase_price: '',
  currency: 'INR',
  seller_name: '',
  invoice_number: '',
  warranty_provider: '',
  warranty_duration_months: '',
  extended_warranty_details: '',
  notes: '',
};

export function ProductsPage() {
  const [pageData, setPageData] = useState({ items: [], page: 1, page_size: PAGE_SIZE, total_items: 0, total_pages: 0 });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [sort, setSort] = useState('updated_desc');

  useEffect(() => {
    setPage(1);
  }, [search, statusFilter, sort]);

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true);
      api
        .listProducts({ search, warranty_status: statusFilter, sort, page, page_size: PAGE_SIZE })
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
  }, [search, statusFilter, sort, page]);

  const products = pageData.items || [];

  return (
    <div className="stack-md fade-in">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h2 style={{ fontSize: 'var(--text-page)', fontWeight: 700 }}>My Products</h2>
          <p className="text-muted text-sm">Digital Product Passports saved in your account.</p>
        </div>
        <Link to="/products/new" className="btn btn-primary btn-sm">
          <Plus size={15} /> <span>Add product</span>
        </Link>
      </div>

      <div className="card" style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
        <div style={{ position: 'relative', flex: '1 1 220px' }}>
          <Search size={16} style={{ position: 'absolute', left: 11, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} aria-hidden="true" />
          <input
            type="text"
            className="input"
            style={{ paddingLeft: 36 }}
            placeholder="Search name, brand, model, or invoice..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="select" style={{ width: 170 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All warranties</option>
          <option value="Active">Active</option>
          <option value="Expired">Expired</option>
          <option value="Unknown">Unknown</option>
        </select>
        <select className="select" style={{ width: 185 }} value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="updated_desc">Recently updated</option>
          <option value="expiry_asc">Expiring soonest</option>
          <option value="purchase_desc">Newest purchase</option>
          <option value="purchase_asc">Oldest purchase</option>
        </select>
      </div>

      {loading ? (
        <div className="card loading-card"><div className="spinner" /></div>
      ) : products.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 36 }}>
          <Package size={36} color="var(--text-muted)" style={{ margin: '0 auto 10px' }} aria-hidden="true" />
          <p className="text-muted text-sm">No registered products match your filters.</p>
          <Link to="/products/new" className="btn btn-primary mt-3">Register a product</Link>
        </div>
      ) : (
        <div className="stack-md">
          <div className="sources-grid">
            {products.map((p) => (
              <Link key={p.id} to={`/products/${p.id}`} className="source-card card-hover" style={{ textDecoration: 'none' }}>
                <div className="source-card-top">
                  <span className="badge badge-neutral">{p.category || 'Product'}</span>
                  <span className={`badge ${p.warranty_status === 'Active' ? 'badge-success' : p.warranty_status === 'Expired' ? 'badge-error' : 'badge-warning'}`}>
                    {p.warranty_status}
                  </span>
                </div>
                <div className="source-title">{p.product_name}</div>
                <div className="text-muted text-sm">
                  {[p.brand, p.model_number].filter(Boolean).join(' · ') || 'No model specified'}
                </div>
                <div className="text-sm text-muted" style={{ fontVariantNumeric: 'tabular-nums' }}>
                  {p.warranty_expiry_date ? `Expiry: ${p.warranty_expiry_date}` : 'Expiry unverified'}
                  {p.days_remaining != null ? ` (${p.days_remaining}d left)` : ''}
                </div>
                <div className="source-footer">
                  <span>{p.document_count} doc(s) · {p.claim_count} claim(s)</span>
                  <span style={{ fontWeight: 600, color: 'var(--accent-secondary-text)' }}>Open Passport →</span>
                </div>
              </Link>
            ))}
          </div>
          <div className="card" style={{ paddingBlock: 12 }}>
            <PaginationBar
              page={pageData.page}
              pageSize={pageData.page_size}
              totalItems={pageData.total_items}
              totalPages={pageData.total_pages}
              label="products"
              onPageChange={setPage}
            />
          </div>
        </div>
      )}
    </div>
  );
}

export function AddProductPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ ...EMPTY_FORM });
  const [docId, setDocId] = useState(null);
  const [docName, setDocName] = useState('');
  const [docSize, setDocSize] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [duplicatePrompt, setDuplicatePrompt] = useState(false);

  const processFile = async (file) => {
    if (!file) return;
    setError(null);
    setExtracting(true);
    try {
      const res = await api.extractProductInvoice(file);
      const ex = res.extraction?.extracted_invoice || {};
      setDocId(res.document_id);
      setDocName(res.document_name);
      setDocSize(file.size);
      setForm((prev) => ({
        ...prev,
        product_name: ex.product_name || prev.product_name,
        brand: ex.brand || prev.brand,
        manufacturer: ex.manufacturer || prev.manufacturer,
        model_number: ex.model_number || prev.model_number,
        serial_number: ex.serial_number || prev.serial_number,
        category: ex.product_category || prev.category,
        purchase_date: ex.purchase_date || prev.purchase_date,
        purchase_price: ex.purchase_price != null ? String(ex.purchase_price) : prev.purchase_price,
        currency: ex.currency || 'INR',
        seller_name: ex.seller_name || prev.seller_name,
        invoice_number: ex.invoice_number || prev.invoice_number,
        warranty_provider: ex.warranty_provider || prev.warranty_provider,
      }));
      // Automatically expand so user can verify/confirm extracted details before saving
      setManualOpen(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setExtracting(false);
    }
  };

  const submit = async (confirmDuplicate = false) => {
    setError(null);
    if (saving) return;
    if (!form.product_name.trim()) {
      setManualOpen(true);
      setError('Please enter at least the product name before saving.');
      window.setTimeout(() => {
        document.getElementById('prod-name')?.focus();
      }, 60);
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...form,
        purchase_price: form.purchase_price !== '' ? Number(form.purchase_price) : null,
        warranty_duration_months: form.warranty_duration_months !== '' ? Number(form.warranty_duration_months) : null,
        document_id: docId,
        confirm_duplicate: confirmDuplicate,
      };
      const created = await api.createProduct(payload);
      navigate(`/products/${created.id}`);
    } catch (err) {
      setManualOpen(true);
      if (err.code === 'DUPLICATE_PRODUCT') {
        setDuplicatePrompt(true);
      }
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="stack-md fade-in"
      style={{
        width: '100%',
        maxWidth: 820,
        marginInline: 'auto',
      }}
    >
      <div>
        <h2 style={{ fontSize: 'var(--text-page)', fontWeight: 700 }}>Add a Product</h2>
        <p className="text-muted text-sm">Upload your invoice for automatic extraction (recommended), or enter details manually below.</p>
      </div>

      {/* PRIMARY CARD — Upload Invoice */}
      <section className="card stack-md" style={{ width: '100%' }}>
        <div>
          <span className="badge badge-dark" style={{ marginBottom: 8 }}>Recommended</span>
          <h3 className="card-title" style={{ fontSize: '1.15rem' }}>Upload purchase invoice</h3>
          <p className="card-subtitle">PDF, JPG, JPEG, or PNG · Maximum size 10 MB. Saved securely to your Document Vault.</p>
        </div>

        <label
          className={`dropzone ${dragging ? 'dragging' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer?.files?.[0];
            if (f) processFile(f);
          }}
        >
          <input
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            hidden
            disabled={extracting}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) processFile(f);
              e.target.value = '';
            }}
          />
          <div className="dropzone-icon" aria-hidden="true">
            {extracting ? <Loader2 size={24} style={{ animation: 'spin 0.9s linear infinite' }} /> : <UploadCloud size={24} />}
          </div>
          <div className="dropzone-title">
            {extracting ? 'Extracting invoice details...' : docName ? `Selected: ${docName}` : 'Drag and drop your invoice here'}
          </div>
          <p className="dropzone-hint">
            {docName
              ? `${(docSize / 1024).toFixed(1)} KB · Details extracted — review below before saving.`
              : 'Supported formats: PDF, JPG, JPEG, PNG · Max 10 MB'}
          </p>
          <span className="btn btn-primary btn-sm">
            {extracting ? 'Processing...' : docName ? 'Replace Invoice' : 'Browse Files'}
          </span>
        </label>

        {docName && (
          <div className="inline-actions" style={{ justifyContent: 'space-between' }}>
            <span className="badge badge-success">Invoice attached to Vault</span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setDocId(null);
                setDocName('');
                setDocSize(0);
              }}
            >
              Remove File
            </button>
          </div>
        )}
      </section>

      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            {error}
            {duplicatePrompt && (
              <div className="mt-2">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => submit(true)}>
                  Add anyway (Confirm not a duplicate)
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* SECONDARY CARD — Collapsed Manual Product Entry */}
      <section className={`ev-accordion ${manualOpen ? 'open' : ''}`} style={{ width: '100%' }}>
        <button
          type="button"
          className="ev-accordion-trigger"
          aria-expanded={manualOpen}
          aria-controls="manual-product-panel"
          onClick={() => setManualOpen((v) => !v)}
          style={{ padding: '18px 22px' }}
        >
          <span className="inline-actions" style={{ gap: 10 }}>
            <Package size={18} color="var(--text-secondary)" aria-hidden="true" />
            <span>Enter details manually</span>
            {form.product_name && !manualOpen && <span className="badge badge-neutral">Draft saved</span>}
          </span>
          <ChevronDown
            size={18}
            color="var(--text-muted)"
            aria-hidden="true"
            style={{ transform: manualOpen ? 'rotate(180deg)' : 'rotate(0deg)', transition: 'transform 200ms ease' }}
          />
        </button>

        {manualOpen && (
          <form
            id="manual-product-panel"
            className="ev-accordion-body stack-md fade-in"
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              submit(false);
            }}
          >
            <div className="form-grid mt-2">
              <div className="field field-full"><label htmlFor="prod-name" className="field-label">Product name *</label><input id="prod-name" className="input" required value={form.product_name} onChange={(e) => setForm((p) => ({ ...p, product_name: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-brand" className="field-label">Brand</label><input id="prod-brand" className="input" value={form.brand} onChange={(e) => setForm((p) => ({ ...p, brand: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-model" className="field-label">Model number</label><input id="prod-model" className="input" value={form.model_number} onChange={(e) => setForm((p) => ({ ...p, model_number: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-cat" className="field-label">Category</label><input id="prod-cat" className="input" placeholder="Smartphone, Laptop, Appliance..." value={form.category} onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-serial" className="field-label">Serial / IMEI</label><input id="prod-serial" className="input" value={form.serial_number} onChange={(e) => setForm((p) => ({ ...p, serial_number: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-date" className="field-label">Purchase date</label><input id="prod-date" type="date" className="input" value={form.purchase_date} onChange={(e) => setForm((p) => ({ ...p, purchase_date: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-price" className="field-label">Purchase price</label><input id="prod-price" type="number" min="0" step="0.01" className="input" value={form.purchase_price} onChange={(e) => setForm((p) => ({ ...p, purchase_price: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-seller" className="field-label">Seller name</label><input id="prod-seller" className="input" value={form.seller_name} onChange={(e) => setForm((p) => ({ ...p, seller_name: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-inv" className="field-label">Invoice number</label><input id="prod-inv" className="input" value={form.invoice_number} onChange={(e) => setForm((p) => ({ ...p, invoice_number: e.target.value }))} /></div>
              <div className="field"><label htmlFor="prod-dur" className="field-label">Warranty duration (months)</label><input id="prod-dur" type="number" min="1" max="240" className="input" placeholder="Leave blank if unknown" value={form.warranty_duration_months} onChange={(e) => setForm((p) => ({ ...p, warranty_duration_months: e.target.value }))} /></div>
              <div className="field field-full">
                <label htmlFor="prod-ext" className="field-label">Extended warranty info (optional)</label>
                <IssueTextarea
                  id="prod-ext"
                  value={form.extended_warranty_details}
                  onChange={(e) => setForm((p) => ({ ...p, extended_warranty_details: e.target.value }))}
                  placeholder="Plan provider, policy number, coverage period, or key terms..."
                  rows={2}
                  maxLength={1000}
                />
              </div>
            </div>
          </form>
        )}
      </section>

      {/* Product-level Action Area — ALWAYS visible outside the manual entry accordion */}
      <div className="actions-bar" style={{ width: '100%' }}>
        <Link to="/products" className="btn btn-secondary">Cancel</Link>
        <button
          type="button"
          className="btn btn-primary btn-lg"
          disabled={saving || extracting}
          onClick={() => submit(false)}
        >
          {saving ? 'Saving...' : 'Save Product Passport'}
        </button>
      </div>
    </div>
  );
}
