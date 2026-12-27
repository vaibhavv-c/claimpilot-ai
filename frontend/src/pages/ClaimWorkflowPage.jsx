import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { RotateCcw, FlaskConical, AlertCircle } from 'lucide-react';
import { useClaim } from '../context/ClaimContext';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { WorkflowStepper } from '../components/layout/WorkflowStepper';
import { ConfirmModal } from '../components/common/ConfirmModal';
import { InvoiceUploadStep } from '../components/invoice/InvoiceUploadStep';
import { VerifyDetailsStep } from '../components/invoice/VerifyDetailsStep';
import { DescribeIssueStep } from '../components/assessment/DescribeIssueStep';
import { ResearchLoadingStep } from '../components/assessment/ResearchLoadingStep';
import { AssessmentResultsStep } from '../components/assessment/AssessmentResultsStep';
import { PrepareClaimStep } from '../components/claim/PrepareClaimStep';

export function ClaimWorkflowPage() {
  const {
    step,
    setStep,
    claimId,
    existingProductContext,
    correctedInvoice,
    issueDescription,
    issueDetails,
    assessment,
    isDemoClaim,
    startOver,
    loadExistingProduct,
    loading,
  } = useClaim();
  const { isAuthenticated } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [showResetModal, setShowResetModal] = useState(false);
  const [reuseError, setReuseError] = useState(null);
  const [creatingPersistent, setCreatingPersistent] = useState(false);

  const isGuestPath = typeof window !== 'undefined' && window.location.pathname === '/guest';
  const preselectId = !isGuestPath && isAuthenticated ? searchParams.get('productId') : null;

  const handleSelectExistingProduct = async (productId) => {
    setReuseError(null);
    const passport = await api.getProductPassport(productId);
    if (!passport?.product) {
      throw new Error('Could not load the selected product.');
    }
    loadExistingProduct(passport.product, passport.documents || []);
  };

  // Preload existing product when navigated from My Products / Product Passport (?productId=...)
  useEffect(() => {
    if (!preselectId) return;
    let cancelled = false;
    api
      .getProductPassport(preselectId)
      .then((passport) => {
        if (!cancelled && passport?.product) {
          loadExistingProduct(passport.product, passport.documents || []);
          // Clear query param cleanly so refresh doesn't overwrite user edits
          setSearchParams({}, { replace: true });
        }
      })
      .catch((err) => {
        if (!cancelled) setReuseError(err.message || 'Could not load the selected product.');
      });
    return () => {
      cancelled = true;
    };
  }, [preselectId, loadExistingProduct, setSearchParams]);

  // Intercept Analyse Warranty when claiming against an existing registered product
  const handleStartPersistentFromExisting = async () => {
    if (!existingProductContext?.productId || creatingPersistent) return false;
    setCreatingPersistent(true);
    setReuseError(null);
    try {
      const created = await api.createPersistentClaim({
        product_id: existingProductContext.productId,
        product_snapshot: {
          product_name: correctedInvoice.product_name || null,
          brand: correctedInvoice.brand || null,
          manufacturer: correctedInvoice.manufacturer || null,
          model_number: correctedInvoice.model_number || null,
          product_category: correctedInvoice.product_category || null,
          serial_number: correctedInvoice.serial_number || null,
          purchase_date: correctedInvoice.purchase_date || null,
          purchase_price: correctedInvoice.purchase_price !== '' ? Number(correctedInvoice.purchase_price) : null,
          currency: correctedInvoice.currency || 'INR',
          seller_name: correctedInvoice.seller_name || null,
          invoice_number: correctedInvoice.invoice_number || null,
          warranty_provider: correctedInvoice.warranty_provider || null,
          warranty_information: correctedInvoice.warranty_information || null,
          extended_warranty_info: correctedInvoice.extended_warranty_info || null,
          country_region: correctedInvoice.country_region || 'India',
        },
        issue_description: issueDescription.trim(),
        issue_start_date: issueDetails.issue_start_date || null,
        reported_damage: issueDetails.physical_damage || 'unknown',
        liquid_damage: issueDetails.liquid_damage || 'unknown',
        previous_repair_details: issueDetails.previous_repair || 'unknown',
        modifications: issueDetails.modifications || 'unknown',
        additional_details: issueDetails.additional_details || null,
        extended_warranty_provider: issueDetails.extended_warranty_provider || null,
      });
      await api.startPersistentInvestigation(created.id);
      await startOver();
      navigate(`/claims/${created.id}`);
      return true;
    } catch (err) {
      setReuseError(err.message || 'Could not start investigation for this product.');
      return false;
    } finally {
      setCreatingPersistent(false);
    }
  };

  let maxReachable = 1;
  if (claimId || existingProductContext) maxReachable = 3;
  if (assessment) maxReachable = 6;

  const hasProgress = Boolean(claimId) || Boolean(existingProductContext) || step > 1;

  const handleConfirmReset = async () => {
    setShowResetModal(false);
    setReuseError(null);
    await startOver();
  };

  return (
    <div className="stack-md">
      <div className="workflow-top" style={{ marginBottom: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <h2 style={{ fontSize: 'var(--text-h3)', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>
            Warranty Claim
          </h2>
          {isDemoClaim && (
            <span className="badge badge-warning">
              <FlaskConical size={12} aria-hidden="true" />
              Synthetic Demo
            </span>
          )}
          {existingProductContext && (
            <span className="badge badge-success">
              Reusing saved product{existingProductContext.documents?.length ? ' & invoice' : ''}
            </span>
          )}
        </div>

        {hasProgress && (
          <button
            type="button"
            className="btn btn-secondary btn-sm no-print"
            onClick={() => setShowResetModal(true)}
            disabled={loading.upload || loading.assess || creatingPersistent}
          >
            <RotateCcw size={14} aria-hidden="true" />
            <span>Start Over</span>
          </button>
        )}
      </div>

      {reuseError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={17} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">{reuseError}</div>
        </div>
      )}

      <WorkflowStepper
        currentStep={step}
        maxReachableStep={maxReachable}
        onStepClick={(target) => setStep(target)}
      />

      {step === 1 && (
        <InvoiceUploadStep
          onSelectExistingProduct={!isGuestPath && isAuthenticated ? handleSelectExistingProduct : null}
        />
      )}
      {step === 2 && <VerifyDetailsStep />}
      {step === 3 && (
        <DescribeIssueStep
          onSubmitOverride={existingProductContext ? handleStartPersistentFromExisting : null}
          submittingOverride={creatingPersistent}
        />
      )}
      {step === 4 && <ResearchLoadingStep />}
      {step === 5 && <AssessmentResultsStep />}
      {step === 6 && <PrepareClaimStep />}

      <ConfirmModal
        open={showResetModal}
        title="Start a new claim?"
        message="This clears your current invoice details, reported issue, assessment, report, and email draft from this temporary session."
        confirmLabel="Clear & Start Over"
        cancelLabel="Keep Working"
        onConfirm={handleConfirmReset}
        onCancel={() => setShowResetModal(false)}
      />
    </div>
  );
}
