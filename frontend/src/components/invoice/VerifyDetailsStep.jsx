import { useState } from 'react';
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, Layers } from 'lucide-react';
import { useClaim } from '../../context/ClaimContext';
import { IssueTextarea } from '../common/IssueTextarea';

export function VerifyDetailsStep() {
  const {
    extractionMeta,
    correctedInvoice,
    userModifiedFields,
    updateInvoiceField,
    selectedCandidateIdx,
    selectProductCandidate,
    setStep,
    isDemoClaim,
    isSyntheticSample,
  } = useClaim();

  const [validationError, setValidationError] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});

  const candidates = extractionMeta?.product_candidates || [];
  const fieldStatusMap = {};
  (extractionMeta?.field_confidence || []).forEach((item) => {
    fieldStatusMap[item.field] = item;
  });

  const isUncertain = (field) => {
    const val = String(correctedInvoice[field] ?? '').trim();
    const meta = fieldStatusMap[field];
    return val === '' || meta?.status === 'low' || meta?.status === 'missing';
  };

  const statusBadge = (field) => {
    if (userModifiedFields.includes(field)) {
      return <span className="badge badge-dark">Edited by you</span>;
    }
    const val = String(correctedInvoice[field] ?? '').trim();
    if (!val) return <span className="badge badge-warning">Missing</span>;
    const meta = fieldStatusMap[field];
    if (meta?.status === 'low') return <span className="badge badge-warning">Verify</span>;
    if (meta?.status === 'medium') return <span className="badge badge-neutral">Extracted</span>;
    return <span className="badge badge-success">From invoice</span>;
  };

  const handleContinue = () => {
    const nextErrors = {};
    if (!correctedInvoice.product_name.trim() && !correctedInvoice.brand.trim()) {
      nextErrors.product_name = 'Enter the product name or brand before continuing.';
      nextErrors.brand = 'Or enter the manufacturer/brand name.';
      setFieldErrors(nextErrors);
      setValidationError('Please provide at least the product name or brand before continuing to describe the issue.');
      window.setTimeout(() => document.getElementById('verify-product-name')?.focus(), 40);
      return;
    }
    if (
      correctedInvoice.purchase_date.trim() &&
      !/^\d{4}-\d{2}-\d{2}$/.test(correctedInvoice.purchase_date.trim())
    ) {
      nextErrors.purchase_date = 'Use YYYY-MM-DD format.';
      setFieldErrors(nextErrors);
      setValidationError('Purchase date must use YYYY-MM-DD format (or leave blank if unavailable).');
      window.setTimeout(() => document.getElementById('verify-purchase-date')?.focus(), 40);
      return;
    }
    if (
      correctedInvoice.purchase_price.trim() &&
      (Number.isNaN(Number(correctedInvoice.purchase_price)) ||
        Number(correctedInvoice.purchase_price) < 0)
    ) {
      nextErrors.purchase_price = 'Enter a non-negative number.';
      setFieldErrors(nextErrors);
      setValidationError('Purchase price must be a valid non-negative number (or leave blank).');
      window.setTimeout(() => document.getElementById('verify-purchase-price')?.focus(), 40);
      return;
    }
    setFieldErrors({});
    setValidationError(null);
    setStep(3);
  };

  return (
    <div className="card stack-md">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <h2 className="card-title">Verify extracted invoice details</h2>
          <p className="card-subtitle">
            Source file: <strong>{extractionMeta?.filename || 'Uploaded invoice'}</strong>
            {isDemoClaim ? ' · Offline Demo Fixture' : isSyntheticSample ? ' · Synthetic Sample (Extracted Live by Gemini)' : ''}
          </p>
        </div>
        {extractionMeta?.confidence && (
          <span className={`badge ${extractionMeta.confidence === 'high' ? 'badge-success' : 'badge-warning'}`}>
            Extraction clarity: {extractionMeta.confidence}
          </span>
        )}
      </div>

      <div className="alert alert-warning" role="status">
        <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
        <div className="alert-content">
          <div className="alert-title">
            Please verify these details. AI-extracted information may contain errors.
          </div>
          <div>
            Badges clearly distinguish values <strong>extracted from the invoice</strong> from values <strong>edited by you</strong>. Leave unknown details blank rather than guessing.
          </div>
        </div>
      </div>

      {validationError && (
        <div className="alert alert-error" role="alert">
          <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">{validationError}</div>
        </div>
      )}

      {candidates.length > 1 && (
        <div className="card-subtle">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 14, marginBottom: 4 }}>
            <Layers size={16} aria-hidden="true" />
            <span>Multiple products found on this invoice</span>
          </div>
          <p className="text-muted text-sm">Select the exact product this warranty claim is for:</p>
          <div className="candidate-grid">
            {candidates.map((cand, idx) => (
              <button
                key={`${cand.product_name || 'item'}-${idx}`}
                type="button"
                className={`candidate-card ${selectedCandidateIdx === idx ? 'selected' : ''}`}
                onClick={() => selectProductCandidate(idx, cand)}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <strong style={{ fontSize: 13.5 }}>{cand.product_name || `Product ${idx + 1}`}</strong>
                  {selectedCandidateIdx === idx && <CheckCircle2 size={16} color="var(--success)" aria-hidden="true" />}
                </div>
                <div className="text-muted text-sm mt-2">
                  {[cand.brand, cand.model_number].filter(Boolean).join(' · ') || 'No model specified'}
                </div>
                {cand.purchase_price != null && (
                  <div className="text-sm" style={{ fontWeight: 600, marginTop: 4 }}>
                    {cand.currency ? `${cand.currency} ` : ''}{cand.purchase_price}
                  </div>
                )}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Product Details */}
      <div className="form-section">
        <div className="form-section-title">Product details</div>
        <div className="form-grid">
          <label className="field field-full">
            <span className="field-label">
              <span>Product name</span>
              {statusBadge('product_name')}
            </span>
            <input
              id="verify-product-name"
              type="text"
              maxLength={250}
              className={`input ${isUncertain('product_name') ? 'uncertain' : ''}`}
              aria-invalid={fieldErrors.product_name ? 'true' : undefined}
              style={fieldErrors.product_name ? { borderColor: 'var(--error)' } : undefined}
              value={correctedInvoice.product_name}
              onChange={(e) => {
                updateInvoiceField('product_name', e.target.value);
                if (fieldErrors.product_name) setFieldErrors({});
              }}
              placeholder="e.g., Samsung Galaxy S24 5G"
            />
            {fieldErrors.product_name && (
              <span className="text-sm" style={{ color: 'var(--error-text)', fontSize: '0.8rem' }}>{fieldErrors.product_name}</span>
            )}
          </label>
          <label className="field">
            <span className="field-label">
              <span>Brand / manufacturer</span>
              {statusBadge('brand')}
            </span>
            <input
              id="verify-brand"
              type="text"
              maxLength={120}
              className={`input ${isUncertain('brand') ? 'uncertain' : ''}`}
              aria-invalid={fieldErrors.brand ? 'true' : undefined}
              style={fieldErrors.brand ? { borderColor: 'var(--error)' } : undefined}
              value={correctedInvoice.brand}
              onChange={(e) => {
                updateInvoiceField('brand', e.target.value);
                if (fieldErrors.brand) setFieldErrors({});
              }}
              placeholder="e.g., Samsung, Apple, Dell, LG"
            />
            {fieldErrors.brand && (
              <span className="text-sm" style={{ color: 'var(--error-text)', fontSize: '0.8rem' }}>{fieldErrors.brand}</span>
            )}
          </label>
          <label className="field">
            <span className="field-label">
              <span>Model number</span>
              {statusBadge('model_number')}
            </span>
            <input
              type="text"
              className={`input ${isUncertain('model_number') ? 'uncertain' : ''}`}
              value={correctedInvoice.model_number}
              onChange={(e) => updateInvoiceField('model_number', e.target.value)}
              placeholder="e.g., SM-S921B/DS"
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Product category</span>
              {statusBadge('product_category')}
            </span>
            <input
              type="text"
              className="input"
              value={correctedInvoice.product_category}
              onChange={(e) => updateInvoiceField('product_category', e.target.value)}
              placeholder="e.g., Smartphone, Laptop, Refrigerator"
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Serial number / IMEI (optional)</span>
              {statusBadge('serial_number')}
            </span>
            <input
              type="text"
              className="input"
              value={correctedInvoice.serial_number}
              onChange={(e) => updateInvoiceField('serial_number', e.target.value)}
              placeholder="Usually found on box or device settings"
            />
          </label>
        </div>
      </div>

      {/* Purchase Information */}
      <div className="form-section">
        <div className="form-section-title">Purchase information</div>
        <div className="form-grid-3">
          <label className="field">
            <span className="field-label">
              <span>Purchase date</span>
              {statusBadge('purchase_date')}
            </span>
            <input
              id="verify-purchase-date"
              type="date"
              className={`input ${isUncertain('purchase_date') ? 'uncertain' : ''}`}
              aria-invalid={fieldErrors.purchase_date ? 'true' : undefined}
              value={correctedInvoice.purchase_date}
              onChange={(e) => {
                updateInvoiceField('purchase_date', e.target.value);
                if (fieldErrors.purchase_date) setFieldErrors((p) => ({ ...p, purchase_date: undefined }));
              }}
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Purchase price</span>
              {statusBadge('purchase_price')}
            </span>
            <input
              id="verify-purchase-price"
              type="number"
              min="0"
              step="0.01"
              className={`input ${isUncertain('purchase_price') ? 'uncertain' : ''}`}
              aria-invalid={fieldErrors.purchase_price ? 'true' : undefined}
              value={correctedInvoice.purchase_price}
              onChange={(e) => {
                updateInvoiceField('purchase_price', e.target.value);
                if (fieldErrors.purchase_price) setFieldErrors((p) => ({ ...p, purchase_price: undefined }));
              }}
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Currency (ISO)</span>
              {statusBadge('currency')}
            </span>
            <input
              type="text"
              maxLength={6}
              className={`input ${isUncertain('currency') ? 'uncertain' : ''}`}
              value={correctedInvoice.currency}
              onChange={(e) => updateInvoiceField('currency', e.target.value.toUpperCase())}
              placeholder="INR"
            />
          </label>
        </div>
      </div>

      {/* Seller, Invoice & Region */}
      <div className="form-section">
        <div className="form-section-title">Seller, invoice &amp; region</div>
        <div className="form-grid-3">
          <label className="field">
            <span className="field-label">
              <span>Seller name</span>
              {statusBadge('seller_name')}
            </span>
            <input
              type="text"
              className={`input ${isUncertain('seller_name') ? 'uncertain' : ''}`}
              value={correctedInvoice.seller_name}
              onChange={(e) => updateInvoiceField('seller_name', e.target.value)}
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Invoice number</span>
              {statusBadge('invoice_number')}
            </span>
            <input
              type="text"
              className={`input ${isUncertain('invoice_number') ? 'uncertain' : ''}`}
              value={correctedInvoice.invoice_number}
              onChange={(e) => updateInvoiceField('invoice_number', e.target.value)}
            />
          </label>
          <label className="field">
            <span className="field-label">
              <span>Country / region</span>
            </span>
            <input
              type="text"
              className="input"
              value={correctedInvoice.country_region}
              onChange={(e) => updateInvoiceField('country_region', e.target.value)}
              placeholder="India"
            />
          </label>
        </div>
      </div>

      {/* Warranty printed on invoice */}
      <div className="form-section">
        <div className="form-section-title">Warranty information</div>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="verify-warranty-info" className="field-label">
              <span>Warranty text printed on invoice</span>
              {statusBadge('warranty_information')}
            </label>
            <IssueTextarea
              id="verify-warranty-info"
              className={isUncertain('warranty_information') ? 'uncertain' : ''}
              rows={3}
              maxLength={1000}
              value={correctedInvoice.warranty_information}
              onChange={(e) => updateInvoiceField('warranty_information', e.target.value)}
              placeholder="Leave blank if none printed — the agent will research official terms."
            />
          </div>
          <div className="stack-sm">
            <label className="field">
              <span className="field-label">Warranty provider (optional)</span>
              <input
                type="text"
                maxLength={150}
                className="input"
                value={correctedInvoice.warranty_provider}
                onChange={(e) => updateInvoiceField('warranty_provider', e.target.value)}
                placeholder="e.g., Samsung India"
              />
            </label>
            <div className="field">
              <label htmlFor="verify-ext-warranty" className="field-label">Extended warranty / plan info (optional)</label>
              <IssueTextarea
                id="verify-ext-warranty"
                as="input"
                maxLength={500}
                value={correctedInvoice.extended_warranty_info}
                onChange={(e) => updateInvoiceField('extended_warranty_info', e.target.value)}
                placeholder="e.g., OneAssist / AppleCare+ / Samsung Care+"
                showBar={false}
              />
            </div>
          </div>
        </div>
      </div>

      <div className="actions-bar">
        <button type="button" className="btn btn-secondary" onClick={() => setStep(1)}>
          <ArrowLeft size={16} aria-hidden="true" />
          <span>Back to Upload</span>
        </button>
        <button type="button" className="btn btn-primary btn-lg" onClick={handleContinue}>
          <span>Confirm Details &amp; Continue</span>
          <ArrowRight size={17} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
