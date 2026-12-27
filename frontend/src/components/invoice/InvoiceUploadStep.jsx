import { useEffect, useRef, useState } from 'react';
import {
  UploadCloud,
  FileText,
  X,
  ArrowRight,
  AlertCircle,
  ShieldCheck,
  FlaskConical,
  Loader2,
  Sparkles,
  Download,
  Package,
  Search,
} from 'lucide-react';
import { useClaim } from '../../context/ClaimContext';
import { useAuth } from '../../context/AuthContext';
import { api } from '../../services/api';
import { formatBytes, validateInvoiceFileClient } from '../../utils/formatters';

export function InvoiceUploadStep({ onSelectExistingProduct = null, initialMode = 'upload' }) {
  const {
    uploadedFile,
    setUploadedFile,
    extractInvoice,
    loadSampleLiveClaim,
    loadDemoClaim,
    loading,
    error,
    setError,
    health,
    claimId,
    setStep,
  } = useClaim();
  const { isAuthenticated } = useAuth();
  const isGuestPath = typeof window !== 'undefined' && window.location.pathname === '/guest';
  const canUseExisting = isAuthenticated && !isGuestPath && typeof onSelectExistingProduct === 'function';

  const fileInputRef = useRef(null);
  const [mode, setMode] = useState(canUseExisting ? initialMode : 'upload');
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);

  // Existing registered products state (never fetched in Guest Demo!)
  const [products, setProducts] = useState([]);
  const [productsLoading, setProductsLoading] = useState(false);
  const [productSearch, setProductSearch] = useState('');
  const [selectingProductId, setSelectingProductId] = useState(null);

  useEffect(() => {
    if (!canUseExisting || mode !== 'existing') return;
    let cancelled = false;
    setProductsLoading(true);
    api
      .listProducts({ search: productSearch.trim() || undefined })
      .then((res) => {
        if (!cancelled) setProducts(Array.isArray(res) ? res : (res?.items || []));
      })
      .catch(() => {
        if (!cancelled) setProducts([]);
      })
      .finally(() => {
        if (!cancelled) setProductsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [canUseExisting, mode, productSearch]);

  useEffect(() => {
    if (!uploadedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(uploadedFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [uploadedFile]);

  const handleSelectedFile = (file) => {
    setError(null);
    const validationError = validateInvoiceFileClient(file);
    if (validationError) {
      // Preserve any previously valid file and preview on invalid replacement
      setLocalError(validationError);
      return;
    }
    setLocalError(null);
    setUploadedFile(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    const files = e.dataTransfer?.files;
    if (files && files.length > 0) handleSelectedFile(files[0]);
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) handleSelectedFile(file);
    // Reset value so the same file can be selected again after removal
    e.target.value = '';
  };

  const handleRemove = () => {
    setUploadedFile(null);
    setLocalError(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handlePickExisting = async (prod) => {
    if (!onSelectExistingProduct || selectingProductId) return;
    setSelectingProductId(prod.id);
    setLocalError(null);
    try {
      await onSelectExistingProduct(prod.id);
    } catch (err) {
      setLocalError(err.message || 'Could not load the selected product.');
    } finally {
      setSelectingProductId(null);
    }
  };

  const isImage = uploadedFile && uploadedFile.type.startsWith('image/');
  const isPdf = uploadedFile && uploadedFile.type === 'application/pdf';
  const displayedError = localError || (error?.scope === 'upload' ? error.message : null);
  const liveReady = health.status === 'connected' && health.services_ready && !health.demo_mode;

  return (
    <div className="card stack-md">
      {/* Shared hidden file input so Replace always works without showing dropzone */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
        onChange={handleFileChange}
        hidden
      />

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <h2 className="card-title">
            {mode === 'existing' ? 'Select an existing product' : 'Upload your purchase invoice'}
          </h2>
          <p className="card-subtitle">
            {mode === 'existing'
              ? 'Reuse a registered product and its saved invoice — no duplicate upload or extraction needed.'
              : 'Provide your invoice (PDF, JPG, JPEG, or PNG · max 10 MB), confirm details, then explicitly click Analyse Warranty.'}
          </p>
        </div>

        {canUseExisting && (
          <div className="tabs" role="tablist" aria-label="Claim starting source">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'existing'}
              className={`tab-btn ${mode === 'existing' ? 'active' : ''}`}
              onClick={() => setMode('existing')}
            >
              <Package size={14} style={{ marginRight: 6, verticalAlign: -2 }} aria-hidden="true" />
              Select Existing Product
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'upload'}
              className={`tab-btn ${mode === 'upload' ? 'active' : ''}`}
              onClick={() => setMode('upload')}
            >
              <UploadCloud size={14} style={{ marginRight: 6, verticalAlign: -2 }} aria-hidden="true" />
              Upload New Invoice
            </button>
          </div>
        )}
      </div>

      {displayedError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            <div className="alert-title">Action needed</div>
            <div>{displayedError}</div>
          </div>
        </div>
      )}

      {/* OPTION 1 — Reuse Existing Registered Product & Linked Invoice */}
      {canUseExisting && mode === 'existing' ? (
        <div className="stack-sm">
          <div style={{ position: 'relative' }}>
            <Search size={15} style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} aria-hidden="true" />
            <input
              type="search"
              className="input"
              style={{ paddingLeft: 36 }}
              placeholder="Search your products by name, brand, model, or invoice ref..."
              value={productSearch}
              onChange={(e) => setProductSearch(e.target.value)}
            />
          </div>

          {productsLoading ? (
            <div className="card-subtle loading-card" style={{ padding: 24 }}>
              <div className="spinner" aria-hidden="true" />
              <p className="text-muted text-sm">Loading your registered products...</p>
            </div>
          ) : products.length === 0 ? (
            <div className="card-subtle stack-sm" style={{ textAlign: 'center', padding: 28 }}>
              <Package size={24} color="var(--text-muted)" style={{ marginInline: 'auto' }} aria-hidden="true" />
              <p className="text-muted text-sm">No registered products matched your search.</p>
              <div>
                <button type="button" className="btn btn-primary btn-sm" onClick={() => setMode('upload')}>
                  Upload New Invoice Instead
                </button>
              </div>
            </div>
          ) : (
            <div className="stack-sm">
              {products.map((p) => {
                const isPicking = selectingProductId === p.id;
                return (
                  <div
                    key={p.id}
                    className="src-row"
                    style={{
                      display: 'flex',
                      flexDirection: 'row',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ flex: 1, minWidth: 200 }}>
                      <div className="inline-actions" style={{ gap: 8, marginBottom: 3 }}>
                        <strong style={{ fontSize: '0.96rem' }}>{p.product_name}</strong>
                        <span className={`badge ${p.warranty_status === 'Active' ? 'badge-success' : p.warranty_status === 'Expired' ? 'badge-error' : 'badge-warning'}`}>
                          {p.warranty_status}
                        </span>
                      </div>
                      <div className="text-muted text-sm">
                        {[p.brand, p.model_number, p.purchase_date].filter(Boolean).join(' · ') || 'Registered product'}
                        {p.invoice_number ? ` · Ref ${p.invoice_number}` : ''}
                      </div>
                      <div className="mt-2">
                        <span className={`badge ${p.document_count > 0 ? 'badge-success' : 'badge-warning'}`}>
                          {p.document_count > 0
                            ? `${p.document_count} saved document(s) — invoice reused`
                            : 'No invoice file attached'}
                        </span>
                      </div>
                    </div>

                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={Boolean(selectingProductId)}
                      onClick={() => handlePickExisting(p)}
                    >
                      {isPicking ? (
                        <>
                          <Loader2 size={14} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />
                          <span>Loading...</span>
                        </>
                      ) : (
                        <>
                          <span>Use Product</span>
                          <ArrowRight size={14} aria-hidden="true" />
                        </>
                      )}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        /* OPTION 2 — Dynamic Single-Document Upload / Preview (NEVER show both simultaneously!) */
        <>
          {!uploadedFile ? (
            <>
              <div className="alert alert-info">
                <ShieldCheck size={18} className="alert-icon" aria-hidden="true" />
                <div className="alert-content">
                  <div className="alert-title">Privacy &amp; AI processing notice</div>
                  <div>
                    Invoices are processed to extract warranty-relevant facts only. Personal identifiers are never sent to web search.
                  </div>
                </div>
              </div>

              <div
                className={`dropzone ${dragging ? 'dragging' : ''}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                aria-label="Upload invoice file area. Press Enter or Space to browse files."
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    fileInputRef.current?.click();
                  }
                }}
              >
                <div className="dropzone-icon" aria-hidden="true">
                  <UploadCloud size={26} />
                </div>
                <div className="dropzone-title">
                  {dragging ? 'Drop your invoice here' : 'Drag and drop your invoice here'}
                </div>
                <p className="dropzone-hint">
                  Supported formats: PDF, JPG, JPEG, PNG · Maximum size: 10 MB
                </p>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    fileInputRef.current?.click();
                  }}
                >
                  Browse Files
                </button>
              </div>
            </>
          ) : (
            /* STATE 2 — Selected Document Preview replaces dropzone entirely */
            <div className="stack-sm fade-in">
              <div className="file-preview-card">
                <div className="file-thumb">
                  {isImage && previewUrl ? (
                    <img src={previewUrl} alt="Selected invoice thumbnail" style={{ objectFit: 'cover' }} />
                  ) : (
                    <FileText size={32} color="var(--text)" aria-hidden="true" />
                  )}
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 700, fontSize: 14.5, wordBreak: 'break-word' }}>
                    {uploadedFile.name}
                  </div>
                  <div className="text-muted text-sm mt-2">
                    {formatBytes(uploadedFile.size)} · {uploadedFile.type || 'Invoice document'}
                    {loading.upload ? ' · Extracting details...' : ''}
                  </div>
                </div>
                <div className="inline-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={loading.upload}
                  >
                    Replace
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleRemove}
                    aria-label="Remove selected file"
                  >
                    <X size={15} aria-hidden="true" />
                    <span>Remove</span>
                  </button>
                </div>
              </div>

              {isImage && previewUrl && (
                <div
                  style={{
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-md)',
                    background: 'var(--surface-subtle)',
                    padding: 12,
                    display: 'flex',
                    justifyContent: 'center',
                    maxHeight: 460,
                    overflow: 'auto',
                  }}
                >
                  <img
                    src={previewUrl}
                    alt="Invoice document preview"
                    style={{ maxWidth: '100%', maxHeight: 430, height: 'auto', objectFit: 'contain', borderRadius: 6 }}
                  />
                </div>
              )}

              {isPdf && previewUrl && (
                <iframe src={previewUrl} title="PDF invoice preview" className="pdf-embed" style={{ width: '100%', minHeight: 420 }} />
              )}
            </div>
          )}

          {/* Synthetic sample invoice for LIVE AI testing */}
          {liveReady && !uploadedFile && (
            <div
              className="agent-branch-note"
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 14,
                flexWrap: 'wrap',
              }}
            >
              <div style={{ display: 'flex', gap: 10, alignItems: 'center', minWidth: 0, flex: 1 }}>
                <Sparkles size={18} color="var(--accent-secondary)" aria-hidden="true" style={{ flexShrink: 0 }} />
                <div className="text-sm">
                  <strong>Live AI sample claim:</strong> Test real Gemini extraction and live Tavily research using a visibly labelled <em>synthetic</em> Samsung Galaxy S24 invoice PDF.
                </div>
              </div>
              <div className="inline-actions">
                <a href={api.getSampleInvoicePdfUrl()} className="btn btn-secondary btn-sm" download>
                  <Download size={14} aria-hidden="true" />
                  <span>Download PDF</span>
                </a>
                <button
                  type="button"
                  className="btn btn-dark btn-sm"
                  onClick={loadSampleLiveClaim}
                  disabled={loading.upload}
                >
                  {loading.upload ? 'Extracting...' : 'Run Sample (Live AI)'}
                </button>
              </div>
            </div>
          )}

          {/* Offline Demo Mode button strictly when backend explicitly enables DEMO_MODE */}
          {health.status === 'connected' && health.demo_mode && !uploadedFile && (
            <div
              className="alert alert-warning"
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 14,
                flexWrap: 'wrap',
              }}
            >
              <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                <FlaskConical size={18} aria-hidden="true" />
                <div className="text-sm">
                  <strong>Offline DEMO MODE active:</strong> Load a synthetic fixture without external API calls.
                </div>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={loadDemoClaim} disabled={loading.upload}>
                Load Offline Demo Fixture
              </button>
            </div>
          )}

          <div className="actions-bar">
            <div>
              {claimId && (
                <button type="button" className="btn btn-secondary" onClick={() => setStep(2)} disabled={loading.upload}>
                  Return to Extracted Details
                </button>
              )}
            </div>
            <button
              type="button"
              className="btn btn-primary btn-lg"
              disabled={!uploadedFile || loading.upload || health.status === 'disconnected'}
              onClick={() => extractInvoice(uploadedFile)}
            >
              {loading.upload ? (
                <>
                  <Loader2 size={17} style={{ animation: 'spin 0.9s linear infinite' }} aria-hidden="true" />
                  <span>Extracting Invoice Details...</span>
                </>
              ) : (
                <>
                  <span>Extract Invoice Details</span>
                  <ArrowRight size={17} aria-hidden="true" />
                </>
              )}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
