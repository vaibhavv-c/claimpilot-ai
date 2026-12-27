import { useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, AlertCircle, Info, AlertTriangle } from 'lucide-react';
import { useClaim } from '../../context/ClaimContext';
import { IssueTextarea } from '../common/IssueTextarea';
import { detectProductContext } from '../../utils/productContext';

const TRI_OPTIONS = [
  { value: 'yes', label: 'Yes' },
  { value: 'no', label: 'No' },
  { value: 'unknown', label: 'Not sure' },
];

function TriStateQuestion({ label, hint, value, onChange, name }) {
  return (
    <div className="field">
      <span className="field-label">{label}</span>
      {hint && <span className="field-hint">{hint}</span>}
      <div className="tristate-group" role="radiogroup" aria-label={label}>
        {TRI_OPTIONS.map((opt) => (
          <button
            key={`${name}-${opt.value}`}
            type="button"
            role="radio"
            aria-checked={value === opt.value}
            className={`tristate-btn ${value === opt.value ? 'selected' : ''}`}
            onClick={() => onChange(opt.value)}
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function DescribeIssueStep({ onSubmitOverride = null, submittingOverride = false }) {
  const {
    correctedInvoice,
    issueDescription,
    updateIssueDescription,
    issueDetails,
    updateIssueField,
    runAssessment,
    setStep,
    loading,
  } = useClaim();

  const [validationError, setValidationError] = useState(null);
  const [issueFieldError, setIssueFieldError] = useState(null);
  const [missingProductIdentity, setMissingProductIdentity] = useState(false);
  const submitLockRef = useRef(false);
  const ctx = detectProductContext({
    productName: correctedInvoice.product_name,
    category: correctedInvoice.product_category,
    notes: correctedInvoice.warranty_information,
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitLockRef.current || loading.assess || submittingOverride) return;

    const hasIdentity = Boolean(
      (correctedInvoice.product_name || '').trim() || (correctedInvoice.brand || '').trim()
    );
    if (!hasIdentity) {
      setMissingProductIdentity(true);
      setIssueFieldError(null);
      setValidationError(
        'Product name or brand is required before analysing warranty terms. Please review your invoice details first.'
      );
      return;
    }
    setMissingProductIdentity(false);

    const cleanedIssue = issueDescription.trim();
    if (cleanedIssue.length < 10) {
      const msg =
        cleanedIssue.length === 0
          ? 'Please describe the observed product issue (cannot be blank or spaces only).'
          : 'Please describe the observed product issue in at least 10 characters so the agent can investigate relevant warranty terms.';
      setIssueFieldError(msg);
      setValidationError(msg);
      const el = document.getElementById('issue-desc-input');
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      el?.focus();
      return;
    }

    setIssueFieldError(null);
    setValidationError(null);
    submitLockRef.current = true;
    try {
      if (typeof onSubmitOverride === 'function') {
        await onSubmitOverride();
        return;
      }
      await runAssessment();
    } finally {
      submitLockRef.current = false;
    }
  };

  const applyExample = () => {
    updateIssueDescription(ctx.example);
    if (ctx.showPhysicalDamage) updateIssueField('physical_damage', 'no');
    if (ctx.showLiquidDamage) updateIssueField('liquid_damage', 'no');
    if (ctx.showPreviousRepair) updateIssueField('previous_repair', 'no');
    if (ctx.showModifications) updateIssueField('modifications', 'no');
    setValidationError(null);
  };

  const hasConditionQuestions =
    ctx.showPhysicalDamage || ctx.showLiquidDamage || ctx.showPreviousRepair || ctx.showModifications;

  return (
    <form className="card stack-md" noValidate onSubmit={handleSubmit}>
      <div>
        <div className="inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <h2 className="card-title">Confirm details &amp; describe the issue</h2>
          <span className="badge badge-neutral">{ctx.label}</span>
        </div>
        <p className="card-subtitle">
          Warranty analysis will only start when you explicitly click <strong>Analyse Warranty</strong>.
        </p>
      </div>

      {/* Explicit user confirmation review summary before launching analysis */}
      <div className="card-subtle">
        <div className="kv-grid">
          <div className="kv-item"><strong>Product / Item</strong>{correctedInvoice.product_name || 'Not provided'}</div>
          <div className="kv-item"><strong>Brand / Model</strong>{[correctedInvoice.brand, correctedInvoice.model_number].filter(Boolean).join(' · ') || 'Not provided'}</div>
          <div className="kv-item"><strong>Purchase Date</strong>{correctedInvoice.purchase_date || 'Missing'}</div>
          <div className="kv-item"><strong>Invoice Ref</strong>{correctedInvoice.invoice_number || 'Missing'}</div>
        </div>
      </div>

      {ctx.unsupportedNotice && (
        <div className="alert alert-warning" role="status">
          <AlertTriangle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content text-sm">
            <strong>Service / Consulting Invoice Detected:</strong> {ctx.unsupportedNotice}
          </div>
        </div>
      )}

      {!ctx.isService && (
        <div className="alert alert-info">
          <Info size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            Describe <strong>observable symptoms</strong>. Answers below are treated as user-reported statements,
            not independently verified facts. Choosing &ldquo;Not sure&rdquo; preserves uncertainty instead of assuming no damage.
          </div>
        </div>
      )}

      {validationError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} className="alert-icon" aria-hidden="true" />
          <div className="alert-content stack-sm">
            <div>{validationError}</div>
            {missingProductIdentity && (
              <div>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep(2)}>
                  Review Product Details
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="field">
        <label htmlFor="issue-desc-input" className="field-label">
          <span>Issue description *</span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            style={{ padding: '4px 10px', fontSize: 12 }}
            onClick={applyExample}
          >
            Use example scenario
          </button>
        </label>
        <IssueTextarea
          id="issue-desc-input"
          value={issueDescription}
          onChange={(e) => {
            updateIssueDescription(e.target.value);
            if (issueFieldError) {
              setIssueFieldError(null);
              setValidationError(null);
            }
          }}
          placeholder={ctx.placeholder}
          rows={4}
          maxLength={2000}
          error={issueFieldError}
          required
        />
      </div>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">When did the issue start? (optional)</span>
          <input
            type="date"
            className="input"
            value={issueDetails.issue_start_date}
            onChange={(e) => updateIssueField('issue_start_date', e.target.value)}
          />
        </label>
        {!ctx.isService && (
          <label className="field">
            <span className="field-label">Extended warranty provider (optional)</span>
            <input
              type="text"
              className="input"
              value={issueDetails.extended_warranty_provider}
              onChange={(e) => updateIssueField('extended_warranty_provider', e.target.value)}
              placeholder="e.g., OneAssist, Acko, Samsung Care+"
            />
          </label>
        )}
      </div>

      {hasConditionQuestions && (
        <div className="form-section">
          <div className="form-section-title">Condition &amp; service history</div>
          <div className="form-grid">
            {ctx.showPhysicalDamage && (
              <TriStateQuestion
                name="physical_damage"
                label="Is there any physical damage?"
                hint="Cracks, dents, drops, bent frame, or broken connectors."
                value={issueDetails.physical_damage}
                onChange={(v) => updateIssueField('physical_damage', v)}
              />
            )}
            {ctx.showLiquidDamage && (
              <TriStateQuestion
                name="liquid_damage"
                label="Is there any liquid or moisture damage?"
                hint="Spills, immersion, rain exposure, or corrosion."
                value={issueDetails.liquid_damage}
                onChange={(v) => updateIssueField('liquid_damage', v)}
              />
            )}
            {ctx.showPreviousRepair && (
              <TriStateQuestion
                name="previous_repair"
                label="Has the product been repaired previously?"
                hint="Authorised or third-party repair attempts."
                value={issueDetails.previous_repair}
                onChange={(v) => updateIssueField('previous_repair', v)}
              />
            )}
            {ctx.showModifications && (
              <TriStateQuestion
                name="modifications"
                label="Has the product been modified?"
                hint="Unauthorised parts, rooting, custom firmware, or opening the enclosure."
                value={issueDetails.modifications}
                onChange={(v) => updateIssueField('modifications', v)}
              />
            )}
          </div>
        </div>
      )}

      <div className="field">
        <label htmlFor="issue-extra-input" className="field-label">Additional relevant details (optional)</label>
        <IssueTextarea
          id="issue-extra-input"
          value={issueDetails.additional_details}
          onChange={(e) => updateIssueField('additional_details', e.target.value)}
          placeholder="Troubleshooting already tried, error codes shown, accessories involved, etc."
          rows={3}
          maxLength={1500}
        />
      </div>

      <div className="actions-bar">
        <button type="button" className="btn btn-secondary" onClick={() => setStep(2)}>
          <ArrowLeft size={16} aria-hidden="true" />
          <span>Back to Invoice Details</span>
        </button>
        <button type="submit" className="btn btn-primary btn-lg" disabled={loading.assess || submittingOverride}>
          <span>{loading.assess || submittingOverride ? 'Starting Analysis...' : 'Analyse Warranty'}</span>
          <ArrowRight size={17} aria-hidden="true" />
        </button>
      </div>
    </form>
  );
}
