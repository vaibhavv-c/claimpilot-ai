import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import { subscribeAuthEvents } from '../utils/authSync';

const ClaimContext = createContext(null);

const EMPTY_INVOICE = {
  product_name: '',
  brand: '',
  manufacturer: '',
  model_number: '',
  product_category: '',
  serial_number: '',
  purchase_date: '',
  purchase_price: '',
  currency: 'INR',
  seller_name: '',
  invoice_number: '',
  warranty_information: '',
  warranty_provider: '',
  extended_warranty_info: '',
  country_region: 'India',
};

const EMPTY_ISSUE_DETAILS = {
  issue_start_date: '',
  physical_damage: 'unknown',
  liquid_damage: 'unknown',
  previous_repair: 'unknown',
  modifications: 'unknown',
  additional_details: '',
  extended_warranty_provider: '',
};

function invoiceToForm(extracted) {
  if (!extracted) return { ...EMPTY_INVOICE };
  return {
    product_name: extracted.product_name ?? '',
    brand: extracted.brand ?? '',
    manufacturer: extracted.manufacturer ?? '',
    model_number: extracted.model_number ?? '',
    product_category: extracted.product_category ?? '',
    serial_number: extracted.serial_number ?? '',
    purchase_date: extracted.purchase_date ?? '',
    purchase_price: extracted.purchase_price != null ? String(extracted.purchase_price) : '',
    currency: extracted.currency ?? '',
    seller_name: extracted.seller_name ?? '',
    invoice_number: extracted.invoice_number ?? '',
    warranty_information: extracted.warranty_information ?? '',
    warranty_provider: extracted.warranty_provider ?? '',
    extended_warranty_info: extracted.extended_warranty_info ?? '',
    country_region: extracted.country_region ?? 'India',
  };
}

function formToInvoicePayload(form) {
  const numRaw = String(form.purchase_price ?? '').trim();
  const parsedPrice = numRaw !== '' && Number.isFinite(Number(numRaw)) ? Number(numRaw) : null;
  const clean = (v) => {
    const t = String(v ?? '').trim();
    return t === '' ? null : t;
  };
  return {
    product_name: clean(form.product_name),
    brand: clean(form.brand),
    manufacturer: clean(form.manufacturer),
    model_number: clean(form.model_number),
    product_category: clean(form.product_category),
    serial_number: clean(form.serial_number),
    purchase_date: clean(form.purchase_date),
    purchase_price: parsedPrice,
    currency: clean(form.currency),
    seller_name: clean(form.seller_name),
    invoice_number: clean(form.invoice_number),
    warranty_information: clean(form.warranty_information),
    warranty_provider: clean(form.warranty_provider),
    extended_warranty_info: clean(form.extended_warranty_info),
    country_region: clean(form.country_region) || 'India',
  };
}

export function ClaimProvider({ children }) {
  const [activePage, setActivePage] = useState('overview'); // overview | claim | how-it-works | help

  const [health, setHealth] = useState({
    status: 'checking',
    demo_mode: false,
    gemini_configured: false,
    tavily_configured: false,
    services_ready: false,
    message: 'Checking backend connection...',
  });

  const [step, setStep] = useState(1); // 1..6
  const [claimId, setClaimId] = useState(null);
  const [isDemoClaim, setIsDemoClaim] = useState(false);
  const [isSyntheticSample, setIsSyntheticSample] = useState(false);
  const [existingProductContext, setExistingProductContext] = useState(null); // { productId, documents }
  const [uploadedFile, setUploadedFile] = useState(null);
  const [extractionMeta, setExtractionMeta] = useState(null);
  const [extractedSnapshot, setExtractedSnapshot] = useState({ ...EMPTY_INVOICE });
  const [correctedInvoice, setCorrectedInvoice] = useState({ ...EMPTY_INVOICE });
  const [userModifiedFields, setUserModifiedFields] = useState([]);
  const [selectedCandidateIdx, setSelectedCandidateIdx] = useState(0);

  const [issueDescription, setIssueDescription] = useState('');
  const [issueDetails, setIssueDetails] = useState({ ...EMPTY_ISSUE_DETAILS });

  const [agentStatus, setAgentStatus] = useState(null);
  const [assessment, setAssessment] = useState(null);
  const [report, setReport] = useState(null);
  const [rejectionResult, setRejectionResult] = useState(null);
  const [emailDraft, setEmailDraft] = useState({
    purpose: 'warranty_claim',
    recipient: '',
    subject: '',
    body: '',
    warnings: [],
    generated: false,
    clarification_required: false,
    is_cautious_draft: false,
    issue_validation: null,
    based_on_key: null,
  });

  const [loading, setLoading] = useState({
    upload: false,
    assess: false,
    report: false,
    email: false,
    rejection: false,
    checklist: false,
  });
  const [error, setError] = useState(null);

  const requestSeqRef = useRef(0);
  const pollTimerRef = useRef(null);
  const assessInFlightRef = useRef(false);
  const emailInFlightRef = useRef(false);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const checkHealth = useCallback(async () => {
    try {
      const data = await api.getHealth();
      setHealth({ status: 'connected', ...data });
    } catch (err) {
      setHealth({
        status: 'disconnected',
        demo_mode: false,
        gemini_configured: false,
        tavily_configured: false,
        services_ready: false,
        message: err.message || 'Backend server is not reachable.',
      });
    }
  }, []);

  useEffect(() => {
    const shouldPollHere = () => {
      if (typeof window === 'undefined') return true;
      if (document.visibilityState !== 'visible') return false;
      const p = window.location.pathname;
      return p !== '/login' && p !== '/register';
    };
    if (shouldPollHere()) {
      checkHealth();
    }
    const interval = window.setInterval(() => {
      if (shouldPollHere()) checkHealth();
    }, 30000);
    const onVis = () => {
      if (shouldPollHere()) checkHealth();
    };
    document.addEventListener('visibilitychange', onVis);
    return () => {
      window.clearInterval(interval);
      document.removeEventListener('visibilitychange', onVis);
    };
  }, [checkHealth]);

  const clearDownstreamResults = useCallback(() => {
    stopPolling();
    emailInFlightRef.current = false;
    setAgentStatus(null);
    setAssessment(null);
    setReport(null);
    setRejectionResult(null);
    setEmailDraft({
      purpose: 'warranty_claim',
      recipient: '',
      subject: '',
      body: '',
      warnings: [],
      generated: false,
      clarification_required: false,
      is_cautious_draft: false,
      issue_validation: null,
      based_on_key: null,
    });
  }, [stopPolling]);

  // Clear stale claim state on BOTH same-tab logout/account-switch and cross-tab logout/session_expired
  useEffect(() => {
    const resetAllClaimState = () => {
      requestSeqRef.current += 1;
      assessInFlightRef.current = false;
      emailInFlightRef.current = false;
      clearDownstreamResults();
      setClaimId(null);
      setExistingProductContext(null);
      setIsDemoClaim(false);
      setIsSyntheticSample(false);
      setUploadedFile(null);
      setExtractionMeta(null);
      setExtractedSnapshot({ ...EMPTY_INVOICE });
      setCorrectedInvoice({ ...EMPTY_INVOICE });
      setUserModifiedFields([]);
      setSelectedCandidateIdx(0);
      setIssueDescription('');
      setIssueDetails({ ...EMPTY_ISSUE_DETAILS });
      setError(null);
      setStep(1);
    };

    const unsubCrossTab = subscribeAuthEvents((ev) => {
      if (typeof window !== 'undefined' && window.location.pathname === '/guest') return;
      if (ev.type === 'logout' || ev.type === 'session_expired') {
        resetAllClaimState();
      }
    });
    const onLocalReset = () => {
      if (typeof window !== 'undefined' && window.location.pathname === '/guest') return;
      resetAllClaimState();
    };
    window.addEventListener('cp_local_auth_reset', onLocalReset);
    return () => {
      unsubCrossTab();
      window.removeEventListener('cp_local_auth_reset', onLocalReset);
    };
  }, [clearDownstreamResults]);

  const updateInvoiceField = useCallback(
    (field, value) => {
      setCorrectedInvoice((prev) => {
        if (prev[field] === value) return prev;
        return { ...prev, [field]: value };
      });
      setUserModifiedFields((prev) => {
        const isChanged = String(value ?? '') !== String(extractedSnapshot[field] ?? '');
        if (isChanged && !prev.includes(field)) return [...prev, field];
        if (!isChanged && prev.includes(field)) return prev.filter((f) => f !== field);
        return prev;
      });
      if (assessment) {
        clearDownstreamResults();
      }
    },
    [assessment, clearDownstreamResults, extractedSnapshot]
  );

  const selectProductCandidate = useCallback(
    (idx, candidate) => {
      setSelectedCandidateIdx(idx);
      setCorrectedInvoice((prev) => ({
        ...prev,
        product_name: candidate.product_name ?? prev.product_name,
        brand: candidate.brand ?? prev.brand,
        model_number: candidate.model_number ?? prev.model_number,
        purchase_price:
          candidate.purchase_price != null ? String(candidate.purchase_price) : prev.purchase_price,
        currency: candidate.currency ?? prev.currency,
        warranty_information: candidate.warranty_information ?? prev.warranty_information,
      }));
      if (assessment) {
        clearDownstreamResults();
      }
    },
    [assessment, clearDownstreamResults]
  );

  const updateIssueField = useCallback(
    (field, value) => {
      setIssueDetails((prev) => ({ ...prev, [field]: value }));
      if (assessment) clearDownstreamResults();
    },
    [assessment, clearDownstreamResults]
  );

  const updateIssueDescription = useCallback(
    (value) => {
      setIssueDescription(value);
      if (assessment) clearDownstreamResults();
    },
    [assessment, clearDownstreamResults]
  );

  const _applyExtractionResponse = useCallback(
    (data, { demo = false, synthetic = false } = {}) => {
      clearDownstreamResults();
      const form = invoiceToForm(data.extracted_invoice);
      setClaimId(data.claim_id);
      setIsDemoClaim(demo || Boolean(data.is_demo));
      setIsSyntheticSample(synthetic || Boolean(data.is_synthetic_sample));
      setExtractionMeta({
        filename: data.filename,
        confidence: data.confidence,
        field_confidence: data.field_confidence || [],
        field_warnings: data.field_warnings || [],
        warnings: data.warnings || [],
        product_candidates: data.product_candidates || [],
        extraction_method: data.extraction_method,
      });
      setExtractedSnapshot(form);
      setCorrectedInvoice(form);
      setUserModifiedFields([]);
      setSelectedCandidateIdx(0);
      // Reset issue inputs so stale text from a previous attempt never leaks into a new product claim
      setIssueDescription('');
      setIssueDetails({ ...EMPTY_ISSUE_DETAILS });
      setError(null);
      setStep(2);
    },
    [clearDownstreamResults]
  );

  const extractInvoice = useCallback(
    async (file) => {
      const seq = ++requestSeqRef.current;
      setError(null);
      setLoading((prev) => ({ ...prev, upload: true }));
      try {
        const data = await api.uploadInvoice(file);
        if (seq !== requestSeqRef.current) return false;
        _applyExtractionResponse(data, { demo: Boolean(data.is_demo), synthetic: false });
        return true;
      } catch (err) {
        if (seq !== requestSeqRef.current) return false;
        setError({ scope: 'upload', message: err.message, code: err.code });
        return false;
      } finally {
        if (seq === requestSeqRef.current) {
          setLoading((prev) => ({ ...prev, upload: false }));
        }
      }
    },
    [_applyExtractionResponse]
  );

  const loadSampleLiveClaim = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    setError(null);
    setLoading((prev) => ({ ...prev, upload: true }));
    try {
      const data = await api.loadSampleLiveInvoice();
      if (seq !== requestSeqRef.current) return false;
      setUploadedFile(null);
      _applyExtractionResponse(data, { demo: false, synthetic: true });
      return true;
    } catch (err) {
      if (seq !== requestSeqRef.current) return false;
      setError({ scope: 'upload', message: err.message, code: err.code });
      return false;
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading((prev) => ({ ...prev, upload: false }));
      }
    }
  }, [_applyExtractionResponse]);

  const loadDemoClaim = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    setError(null);
    setLoading((prev) => ({ ...prev, upload: true }));
    try {
      const data = await api.loadDemoInvoice();
      if (seq !== requestSeqRef.current) return false;
      setUploadedFile(null);
      _applyExtractionResponse(data, { demo: true, synthetic: true });
      return true;
    } catch (err) {
      if (seq !== requestSeqRef.current) return false;
      setError({ scope: 'upload', message: err.message, code: err.code });
      return false;
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading((prev) => ({ ...prev, upload: false }));
      }
    }
  }, [_applyExtractionResponse]);

  const pollAgentUntilDone = useCallback(
    (targetClaimId, seq) => {
      stopPolling();
      const pollOnce = async () => {
        if (seq !== requestSeqRef.current) {
          stopPolling();
          return;
        }
        try {
          const st = await api.getAgentStatus(targetClaimId);
          if (seq !== requestSeqRef.current) return;
          setAgentStatus(st);

          if (st.run_state === 'completed' && st.assessment_ready) {
            stopPolling();
            const full = await api.getAssessment(targetClaimId);
            if (seq !== requestSeqRef.current) return;
            setAssessment(full);
            setReport(null);
            setRejectionResult(null);
            setLoading((prev) => ({ ...prev, assess: false }));
            assessInFlightRef.current = false;
            setStep(5);
          } else if (st.run_state === 'requires_user_input') {
            stopPolling();
            setLoading((prev) => ({ ...prev, assess: false }));
            assessInFlightRef.current = false;
          } else if (st.run_state === 'failed' || st.run_state === 'cancelled') {
            stopPolling();
            setLoading((prev) => ({ ...prev, assess: false }));
            assessInFlightRef.current = false;
            setError({
              scope: 'assess',
              message: st.error_message || 'The agent run could not be completed.',
              retryable: Boolean(st.can_retry),
              fallbackEligible: Boolean(st.can_retry_fallback),
            });
          }
        } catch (err) {
          stopPolling();
          setLoading((prev) => ({ ...prev, assess: false }));
          assessInFlightRef.current = false;
          setError({ scope: 'assess', message: err.message, code: err.code, retryable: Boolean(err.retryable) });
        }
      };

      pollOnce();
      pollTimerRef.current = window.setInterval(pollOnce, 450);
    },
    [stopPolling]
  );

  const loadExistingProduct = useCallback(
    (product, documents = []) => {
      if (!product) return false;
      requestSeqRef.current += 1;
      clearDownstreamResults();
      const form = {
        product_name: product.product_name ?? '',
        brand: product.brand ?? '',
        manufacturer: product.manufacturer ?? '',
        model_number: product.model_number ?? '',
        product_category: product.category ?? '',
        serial_number: product.serial_number ?? '',
        purchase_date: product.purchase_date ?? '',
        purchase_price: product.purchase_price != null ? String(product.purchase_price) : '',
        currency: product.currency ?? 'INR',
        seller_name: product.seller_name ?? '',
        invoice_number: product.invoice_number ?? '',
        warranty_information: product.warranty_duration_months
          ? `${product.warranty_duration_months} months standard warranty`
          : '',
        warranty_provider: product.warranty_provider ?? '',
        extended_warranty_info: product.extended_warranty_details ?? '',
        country_region: 'India',
      };
      setExistingProductContext({ productId: product.id, documents });
      setClaimId(null); // created on submit as persistent claim referencing product_id
      setIsDemoClaim(false);
      setIsSyntheticSample(false);
      setUploadedFile(null);
      setExtractionMeta({
        filename: documents[0]?.display_name || 'Saved product record (no invoice file attached)',
        confidence: 'medium',
        field_confidence: [],
        field_warnings: [],
        warnings: documents.length === 0 ? ['No invoice file is attached to this product yet.'] : [],
        product_candidates: [],
        extraction_method: 'reused_product_record',
      });
      setExtractedSnapshot(form);
      setCorrectedInvoice(form);
      setUserModifiedFields([]);
      setSelectedCandidateIdx(0);
      // Reset issue inputs so stale text from a previous attempt never leaks into a new product claim
      setIssueDescription('');
      setIssueDetails({ ...EMPTY_ISSUE_DETAILS });
      setError(null);
      setStep(2);
      return true;
    },
    [clearDownstreamResults]
  );

  const runAssessment = useCallback(async ({ useFallbackModel = false } = {}) => {
    if (!claimId) {
      setError({ scope: 'assess', message: 'Missing claim session. Please upload your invoice again.' });
      return false;
    }
    if (assessInFlightRef.current) return false;
    assessInFlightRef.current = true;
    const seq = ++requestSeqRef.current;
    stopPolling();
    setError(null);
    setAssessment(null);
    setReport(null);
    setStep(4);
    setLoading((prev) => ({ ...prev, assess: true }));
    try {
      const payload = {
        claim_id: claimId,
        corrected_invoice: formToInvoicePayload(correctedInvoice),
        issue_description: issueDescription.trim(),
        issue_details: {
          issue_start_date: issueDetails.issue_start_date.trim() || null,
          physical_damage: issueDetails.physical_damage,
          liquid_damage: issueDetails.liquid_damage,
          previous_repair: issueDetails.previous_repair,
          modifications: issueDetails.modifications,
          additional_details: issueDetails.additional_details.trim() || null,
          extended_warranty_provider: issueDetails.extended_warranty_provider.trim() || null,
        },
        user_modified_fields: userModifiedFields,
        use_fallback_model: Boolean(useFallbackModel),
      };
      const initialStatus = await api.startAgent(payload);
      if (seq !== requestSeqRef.current) return false;
      setAgentStatus(initialStatus);
      pollAgentUntilDone(claimId, seq);
      return true;
    } catch (err) {
      if (seq !== requestSeqRef.current) return false;
      assessInFlightRef.current = false;
      setLoading((prev) => ({ ...prev, assess: false }));
      setError({ scope: 'assess', message: err.message, code: err.code, retryable: Boolean(err.retryable) });
      return false;
    }
  }, [claimId, correctedInvoice, issueDescription, issueDetails, userModifiedFields, pollAgentUntilDone, stopPolling]);

  const submitClarification = useCallback(
    async (answers) => {
      if (!claimId) return false;
      const seq = ++requestSeqRef.current;
      setError(null);
      setLoading((prev) => ({ ...prev, assess: true }));
      // Mirror answers into form state too
      Object.entries(answers).forEach(([k, v]) => {
        if (k in correctedInvoice && v) {
          setCorrectedInvoice((prev) => ({ ...prev, [k]: v }));
        }
      });
      try {
        const st = await api.submitClarification(claimId, answers);
        if (seq !== requestSeqRef.current) return false;
        setAgentStatus(st);
        pollAgentUntilDone(claimId, seq);
        return true;
      } catch (err) {
        if (seq !== requestSeqRef.current) return false;
        setLoading((prev) => ({ ...prev, assess: false }));
        setError({ scope: 'assess', message: err.message, code: err.code });
        return false;
      }
    },
    [claimId, correctedInvoice, pollAgentUntilDone]
  );

  const cancelAgentRun = useCallback(async () => {
    if (!claimId) return;
    try {
      await api.cancelAgent(claimId);
    } catch {
      // ignore
    }
    stopPolling();
    assessInFlightRef.current = false;
    setLoading((prev) => ({ ...prev, assess: false }));
  }, [claimId, stopPolling]);

  const toggleChecklist = useCallback(
    async (itemId, confirmed) => {
      if (!claimId || !assessment) return;
      setLoading((prev) => ({ ...prev, checklist: true }));
      try {
        const updated = await api.toggleChecklistItem(claimId, itemId, confirmed);
        setAssessment(updated);
        setReport(null);
      } catch {
        // preserve existing state
      } finally {
        setLoading((prev) => ({ ...prev, checklist: false }));
      }
    },
    [claimId, assessment]
  );

  const fetchReport = useCallback(async () => {
    if (!claimId || !assessment) return null;
    if (report && report.claim_id === claimId) return report;
    const seq = ++requestSeqRef.current;
    setError(null);
    setLoading((prev) => ({ ...prev, report: true }));
    try {
      const data = await api.getReport(claimId);
      if (seq !== requestSeqRef.current) return null;
      setReport(data);
      return data;
    } catch (err) {
      if (seq !== requestSeqRef.current) return null;
      setError({ scope: 'report', message: err.message, code: err.code });
      return null;
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading((prev) => ({ ...prev, report: false }));
      }
    }
  }, [claimId, assessment, report]);

  const generateEmailDraft = useCallback(
    async ({ purpose, recipient, rejectionContext = null, issueOverride = null, allowCautiousDraft = false }) => {
      if (!claimId || !assessment) return null;
      if (emailInFlightRef.current) return null;
      emailInFlightRef.current = true;
      const seq = ++requestSeqRef.current;
      const basedOnKey = `${assessment.claim_reference}|${assessment.assessment_date}|${issueOverride ?? assessment.issue?.description ?? ''}|${purpose}`;
      setError(null);
      setLoading((prev) => ({ ...prev, email: true }));
      try {
        const data = await api.generateEmail(claimId, {
          purpose,
          recipient,
          rejectionContext,
          issueOverride,
          allowCautiousDraft,
        });
        if (seq !== requestSeqRef.current) return null;
        setEmailDraft({
          purpose: data.purpose,
          recipient: data.recipient ?? recipient ?? '',
          subject: data.subject || '',
          body: data.body || '',
          warnings: data.warnings || [],
          generated: !data.clarification_required && Boolean(data.body),
          clarification_required: Boolean(data.clarification_required),
          is_cautious_draft: Boolean(data.is_cautious_draft),
          issue_validation: data.issue_validation || null,
          based_on_key: basedOnKey,
        });
        return data;
      } catch (err) {
        if (seq !== requestSeqRef.current) return null;
        setError({ scope: 'email', message: err.message, code: err.code });
        return null;
      } finally {
        emailInFlightRef.current = false;
        if (seq === requestSeqRef.current) {
          setLoading((prev) => ({ ...prev, email: false }));
        }
      }
    },
    [claimId, assessment]
  );

  const runRejectionAssist = useCallback(
    async ({ rejectionReason, manufacturerResponseDate = null }) => {
      if (!claimId || !assessment) return null;
      const seq = ++requestSeqRef.current;
      setError(null);
      setLoading((prev) => ({ ...prev, rejection: true }));
      try {
        const data = await api.analyzeRejection(claimId, {
          rejectionReason,
          manufacturerResponseDate,
        });
        if (seq !== requestSeqRef.current) return null;
        setRejectionResult(data);
        return data;
      } catch (err) {
        if (seq !== requestSeqRef.current) return null;
        setError({ scope: 'rejection', message: err.message, code: err.code });
        return null;
      } finally {
        if (seq === requestSeqRef.current) {
          setLoading((prev) => ({ ...prev, rejection: false }));
        }
      }
    },
    [claimId, assessment]
  );

  const startOver = useCallback(async () => {
    const oldClaimId = claimId;
    requestSeqRef.current += 1;
    stopPolling();
    assessInFlightRef.current = false;
    setClaimId(null);
    setExistingProductContext(null);
    setIsDemoClaim(false);
    setIsSyntheticSample(false);
    setUploadedFile(null);
    setExtractionMeta(null);
    setExtractedSnapshot({ ...EMPTY_INVOICE });
    setCorrectedInvoice({ ...EMPTY_INVOICE });
    setUserModifiedFields([]);
    setSelectedCandidateIdx(0);
    setIssueDescription('');
    setIssueDetails({ ...EMPTY_ISSUE_DETAILS });
    clearDownstreamResults();
    setError(null);
    setStep(1);
    setLoading({
      upload: false,
      assess: false,
      report: false,
      email: false,
      rejection: false,
      checklist: false,
    });

    if (oldClaimId) {
      try {
        await api.deleteClaim(oldClaimId);
      } catch {
        // ignore if already expired
      }
    }
  }, [claimId, clearDownstreamResults, stopPolling]);

  const startNewClaimNav = useCallback(() => {
    setActivePage('claim');
  }, []);

  const value = {
    activePage,
    setActivePage,
    startNewClaimNav,
    health,
    checkHealth,
    step,
    setStep,
    claimId,
    existingProductContext,
    isDemoClaim,
    isSyntheticSample,
    uploadedFile,
    setUploadedFile,
    extractionMeta,
    extractedSnapshot,
    correctedInvoice,
    userModifiedFields,
    updateInvoiceField,
    selectedCandidateIdx,
    selectProductCandidate,
    issueDescription,
    updateIssueDescription,
    issueDetails,
    updateIssueField,
    agentStatus,
    assessment,
    report,
    rejectionResult,
    emailDraft,
    setEmailDraft,
    loading,
    error,
    setError,
    extractInvoice,
    loadExistingProduct,
    loadSampleLiveClaim,
    loadDemoClaim,
    runAssessment,
    submitClarification,
    cancelAgentRun,
    toggleChecklist,
    fetchReport,
    generateEmailDraft,
    runRejectionAssist,
    startOver,
  };

  return <ClaimContext.Provider value={value}>{children}</ClaimContext.Provider>;
}

export function useClaim() {
  const ctx = useContext(ClaimContext);
  if (!ctx) throw new Error('useClaim must be used inside ClaimProvider');
  return ctx;
}
