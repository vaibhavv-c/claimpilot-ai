import { useEffect, useRef, useState } from 'react';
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
    isSyntheticSample,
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
  const submitLockRef = useRef(false);

  const isGuestPath = typeof window !== 'undefined' && window.location.pathname === '/guest';
  const usePersistentWorkflow = !isGuestPath && isAuthenticated;

  const preselectId = usePersistentWorkflow ? searchParams.get('productId') : null;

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

  // Persist ALL authenticated claims to SQLite (whether reusing a registered product OR uploading a new invoice!)
  const handleStartPersistentClaim = async () => {
    if (!usePersistentWorkflow || submitLockRef.current || creatingPersistent) return false;
    submitLockRef.current = true;
    setCreatingPersistent(true);
    setReuseError(null);
    try {
      const parsedPrice = String(correctedInvoice.purchase_price ?? '').trim();
      const created = await api.createPersistentClaim({
        product_id: existingProductContext?.productId || null,
        product_snapshot: {
          product_name: correctedInvoice.product_name?.trim() || null,
          brand: correctedInvoice.brand?.trim() || null,
          manufacturer: correctedInvoice.manufacturer?.trim() || null,
          model_number: correctedInvoice.model_number?.trim() || null,
          product_category: correctedInvoice.product_category?.trim() || null,
          serial_number: correctedInvoice.serial_number?.trim() || null,
          purchase_date: correctedInvoice.purchase_date?.trim() || null,
          purchase_price: parsedPrice !== '' && Number.isFinite(Number(parsedPrice)) ? Number(parsedPrice) : null,
          currency: correctedInvoice.currency?.trim() || 'INR',
          seller_name: correctedInvoice.seller_name?.trim() || null,
          invoice_number: correctedInvoice.invoice_number?.trim() || null,
          warranty_provider: correctedInvoice.warranty_provider?.trim() || null,
          warranty_information: correctedInvoice.warranty_information?.trim() || null,
          extended_warranty_info: correctedInvoice.extended_warranty_info?.trim() || null,
          country_region: correctedInvoice.country_region?.trim() || 'India',
        },
        issue_description: issueDescription.trim(),
        issue_start_date: issueDetails.issue_start_date?.trim() || null,
        reported_damage: issueDetails.physical_damage || 'unknown',
        liquid_damage: issueDetails.liquid_damage || 'unknown',
        previous_repair_details: issueDetails.previous_repair || 'unknown',
        modifications: issueDetails.modifications || 'unknown',
        additional_details: issueDetails.additional_details?.trim() || null,
        extended_warranty_provider: issueDetails.extended_warranty_provider?.trim() || null,
        is_synthetic_sample: Boolean(isSyntheticSample),
      });
      await startOver();
      try {
        await api.startPersistentInvestigation(created.id);
      } catch (invErr) {
        // Claim is safely saved in SQLite as a draft even if investigation start fails
        navigate(`/claims/${created.id}`, {
          state: { investigationStartError: invErr.message || 'Could not start investigation automatically. Please retry from Issue & Run.' },
        });
        return true;
      }
      navigate(`/claims/${created.id}`);
      return true;
    } catch (err) {
      setReuseError(err.message || 'Could not save this claim right now. Please try again.');
      return false;
    } finally {
      submitLockRef.current = false;
      setCreatingPersistent(false);
    }
  };

  const hasProductIdentity = Boolean(
    (correctedInvoice.product_name || '').trim() || (correctedInvoice.brand || '').trim()
  );

  let maxReachable = 1;
  if (claimId || existingProductContext) maxReachable = hasProductIdentity ? 3 : 2;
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
        onStepClick={(target) => {
          if (target >= 3 && !hasProductIdentity) {
            setStep(2);
            return;
          }
          setStep(target);
        }}
      />

      {step === 1 && (
        <InvoiceUploadStep
          onSelectExistingProduct={usePersistentWorkflow ? handleSelectExistingProduct : null}
        />
      )}
      {step === 2 && <VerifyDetailsStep />}
      {step === 3 && (
        <DescribeIssueStep
          onSubmitOverride={usePersistentWorkflow ? handleStartPersistentClaim : null}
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
