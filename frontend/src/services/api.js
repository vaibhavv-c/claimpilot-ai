const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
// In Vite dev we proxy `/api` same-origin so HttpOnly cookies + CSRF work cleanly.
// If VITE_API_BASE_URL points to the backend directly, we support it when configured explicitly.
const API_BASE_URL =
  import.meta.env.DEV && (!RAW_BASE || RAW_BASE.includes('127.0.0.1:8000') || RAW_BASE.includes('localhost:8000'))
    ? ''
    : RAW_BASE;

let _csrfToken = null;
let _unauthorizedHandler = null;
let _authEpoch = 0;
const _pendingAuthControllers = new Set();

const AUTH_ENTRY_PATHS = new Set([
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/google',
  '/api/auth/google/status',
  '/api/auth/logout',
  '/api/auth/me',
]);

export function getCsrfToken() {
  return _csrfToken;
}

export function setCsrfToken(token) {
  _csrfToken = token || null;
}

export function setUnauthorizedHandler(handler) {
  _unauthorizedHandler = typeof handler === 'function' ? handler : null;
}

export function bumpAuthEpoch() {
  _authEpoch += 1;
  _pendingAuthControllers.forEach((ctrl) => {
    try {
      ctrl.abort();
    } catch {
      // ignore
    }
  });
  _pendingAuthControllers.clear();
  return _authEpoch;
}

export function getAuthEpoch() {
  return _authEpoch;
}

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'NETWORK_ERROR', retryable = false, requestId = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.retryable = retryable;
    this.requestId = requestId;
  }
}

async function request(path, { method = 'GET', body = null, timeoutMs = 60000, isFormData = false, skipAuthRedirect = false, extraHeaders = null } = {}) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
  const reqEpoch = _authEpoch;
  const isHealthCheck = path.startsWith('/api/health');
  const isAuthEntry = AUTH_ENTRY_PATHS.has(path.split('?')[0]);
  const isProtectedTrackable = !isHealthCheck && !isAuthEntry && !path.startsWith('/api/invoice/') && !path.startsWith('/api/claim/');
  if (isProtectedTrackable) {
    _pendingAuthControllers.add(controller);
  }

  const headers = { Accept: 'application/json', ...(extraHeaders || {}) };
  const upperMethod = method.toUpperCase();
  if (!headers['X-CSRF-Token'] && _csrfToken && !['GET', 'HEAD', 'OPTIONS'].includes(upperMethod)) {
    headers['X-CSRF-Token'] = _csrfToken;
  }

  let payload = body;
  if (body !== null && !isFormData) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: upperMethod,
      headers,
      body: payload,
      credentials: 'include',
      signal: controller.signal,
    });

    const text = await response.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }
    }

    if (!response.ok) {
      const errObj = data && data.error ? data.error : null;
      const message = errObj?.message || `Request failed (${response.status}). Please try again.`;
      const code = errObj?.code || `HTTP_${response.status}`;
      const retryable = Boolean(errObj?.retryable ?? [429, 502, 503, 504].includes(response.status));
      const requestId = errObj?.request_id || response.headers.get('X-Request-ID') || null;
      if (response.status === 401 && !isAuthEntry && !skipAuthRedirect && reqEpoch === _authEpoch && _unauthorizedHandler) {
        _unauthorizedHandler();
      }
      throw new ApiError(message, { status: response.status, code, retryable, requestId });
    }

    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err && err.name === 'AbortError') {
      if (reqEpoch !== _authEpoch) {
        throw new ApiError('Session ended.', { status: 401, code: 'SESSION_ENDED' });
      }
      throw new ApiError('The request timed out while waiting for the server. Please retry.', {
        status: 0,
        code: 'TIMEOUT',
      });
    }
    throw new ApiError('Unable to reach the ClaimPilot service. Please check your connection and try again.', {
      status: 0,
      code: 'BACKEND_UNREACHABLE',
      retryable: true,
    });
  } finally {
    window.clearTimeout(timeoutId);
    _pendingAuthControllers.delete(controller);
  }
}

export const api = {
  baseUrl: API_BASE_URL,

  // Health
  getHealth: () => request('/api/health', { timeoutMs: 8000 }),

  // Auth
  register: (payload) => request('/api/auth/register', { method: 'POST', body: payload }),
  login: (payload) => request('/api/auth/login', { method: 'POST', body: payload }),
  getGoogleAuthStatus: () => request('/api/auth/google/status', { timeoutMs: 8000 }),
  googleAuth: (payload) => request('/api/auth/google', { method: 'POST', body: payload }),
  linkGoogleAccount: (payload) => request('/api/auth/google/link', { method: 'POST', body: payload }),
  unlinkGoogleAccount: (payload) => request('/api/auth/google/unlink', { method: 'POST', body: payload }),
  logout: (csrfOverride = null) =>
    request('/api/auth/logout', {
      method: 'POST',
      skipAuthRedirect: true,
      extraHeaders: csrfOverride ? { 'X-CSRF-Token': csrfOverride } : null,
    }),
  getMe: () => request('/api/auth/me', { timeoutMs: 10000 }),
  updateProfile: (payload) => request('/api/auth/profile', { method: 'PATCH', body: payload }),
  exportData: () => request('/api/auth/export'),
  deleteAccount: () => request('/api/auth/account', { method: 'DELETE' }),

  // Dashboard
  getDashboardSummary: (expiringDays = 90) =>
    request(`/api/dashboard/summary?expiring_days=${encodeURIComponent(expiringDays)}`),

  // Products & Passport
  listProducts: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') q.set(k, String(v));
    });
    const qs = q.toString();
    return request(`/api/products${qs ? `?${qs}` : ''}`);
  },
  extractProductInvoice: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/products/extract-invoice', { method: 'POST', body: fd, isFormData: true, timeoutMs: 90000 });
  },
  createProduct: (payload) => request('/api/products', { method: 'POST', body: payload }),
  getProductPassport: (id) => request(`/api/products/${encodeURIComponent(id)}`),
  updateProduct: (id, payload) => request(`/api/products/${encodeURIComponent(id)}`, { method: 'PATCH', body: payload }),
  addServiceRecord: (id, payload) => request(`/api/products/${encodeURIComponent(id)}/service-records`, { method: 'POST', body: payload }),
  deleteProduct: (id) => request(`/api/products/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  // Document Vault
  listDocuments: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) q.set(k, String(v));
    });
    const qs = q.toString();
    return request(`/api/documents${qs ? `?${qs}` : ''}`);
  },
  uploadDocument: (file, { productId = '', documentType = 'other', displayName = '' } = {}) => {
    const fd = new FormData();
    fd.append('file', file);
    if (productId) fd.append('product_id', productId);
    fd.append('document_type', documentType);
    if (displayName) fd.append('display_name', displayName);
    return request('/api/documents/upload', { method: 'POST', body: fd, isFormData: true, timeoutMs: 60000 });
  },
  getDocumentDownloadUrl: (id, inline = false) =>
    `${API_BASE_URL}/api/documents/${encodeURIComponent(id)}/download${inline ? '?inline=true' : ''}`,
  renameDocument: (id, displayName) => request(`/api/documents/${encodeURIComponent(id)}`, { method: 'PATCH', body: { display_name: displayName } }),
  attachDocumentToClaim: (docId, claimId) => request(`/api/documents/${encodeURIComponent(docId)}/attach/${encodeURIComponent(claimId)}`, { method: 'POST' }),
  deleteDocument: (id) => request(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  // Persistent Claims (V2)
  listPersistentClaims: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) q.set(k, String(v));
    });
    const qs = q.toString();
    return request(`/api/v2/claims${qs ? `?${qs}` : ''}`);
  },
  createPersistentClaim: (payload) => request('/api/v2/claims', { method: 'POST', body: payload }),
  getPersistentClaim: (id) => request(`/api/v2/claims/${encodeURIComponent(id)}`),
  updatePersistentClaim: (id, payload) => request(`/api/v2/claims/${encodeURIComponent(id)}`, { method: 'PATCH', body: payload }),
  startPersistentInvestigation: (id, { useFallbackModel = false } = {}) =>
    request(
      `/api/v2/claims/${encodeURIComponent(id)}/investigate${useFallbackModel ? '?use_fallback_model=true' : ''}`,
      { method: 'POST' }
    ),
  getPersistentClaimPdfUrl: (id, theme = 'light') =>
    `${API_BASE_URL}/api/v2/claims/${encodeURIComponent(id)}/report.pdf?theme=${encodeURIComponent(theme)}`,
  generatePersistentEmail: (id, payload) => request(`/api/v2/claims/${encodeURIComponent(id)}/email`, { method: 'POST', body: payload }),
  analyzePersistentRejection: (id, payload) => request(`/api/v2/claims/${encodeURIComponent(id)}/rejection-assist`, { method: 'POST', body: payload }),
  deletePersistentClaim: (id) => request(`/api/v2/claims/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  // Reminders
  listReminders: () => request('/api/reminders'),
  createReminder: (payload) => request('/api/reminders', { method: 'POST', body: payload }),
  updateReminder: (id, status) => request(`/api/reminders/${encodeURIComponent(id)}`, { method: 'PATCH', body: { status } }),
  getReminderIcsUrl: (id) => `${API_BASE_URL}/api/reminders/${encodeURIComponent(id)}/export.ics`,

  // Guest / Stateless claim workflow (existing V1 routes preserved)
  uploadInvoice: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/invoice/upload', { method: 'POST', body: fd, isFormData: true, timeoutMs: 90000 });
  },
  loadSampleLiveInvoice: () => request('/api/invoice/sample-live', { method: 'POST', timeoutMs: 90000 }),
  getSampleInvoicePdfUrl: () => `${API_BASE_URL}/api/invoice/sample-pdf`,
  loadDemoInvoice: () => request('/api/invoice/demo', { method: 'POST', timeoutMs: 15000 }),
  startAgent: (payload) => request('/api/claim/agent/start', { method: 'POST', body: payload, timeoutMs: 20000 }),
  getAgentStatus: (claimId) => request(`/api/claim/${encodeURIComponent(claimId)}/agent/status`, { timeoutMs: 12000 }),
  submitClarification: (claimId, answers) => request(`/api/claim/${encodeURIComponent(claimId)}/agent/clarify`, { method: 'POST', body: { answers } }),
  cancelAgent: (claimId) => request(`/api/claim/${encodeURIComponent(claimId)}/agent/cancel`, { method: 'POST' }),
  getAssessment: (claimId) => request(`/api/claim/${encodeURIComponent(claimId)}/assessment`),
  toggleChecklistItem: (claimId, itemId, confirmed) => request(`/api/claim/${encodeURIComponent(claimId)}/checklist`, { method: 'POST', body: { item_id: itemId, confirmed } }),
  getReport: (claimId) => request(`/api/claim/${encodeURIComponent(claimId)}/report`),
  getReportPdfUrl: (claimId, theme = 'light') =>
    `${API_BASE_URL}/api/claim/${encodeURIComponent(claimId)}/report.pdf?theme=${encodeURIComponent(theme)}`,
  getWarrantyIcsUrl: (claimId) => `${API_BASE_URL}/api/claim/${encodeURIComponent(claimId)}/warranty.ics`,
  generateEmail: (claimId, { purpose, recipient, rejectionContext = null, issueOverride = null, allowCautiousDraft = false }) =>
    request(`/api/claim/${encodeURIComponent(claimId)}/email`, {
      method: 'POST',
      body: {
        purpose,
        recipient: recipient || null,
        rejection_context: rejectionContext || null,
        issue_override: issueOverride || null,
        allow_cautious_draft: Boolean(allowCautiousDraft),
      },
    }),
  analyzeRejection: (claimId, { rejectionReason, manufacturerResponseDate = null }) =>
    request(`/api/claim/${encodeURIComponent(claimId)}/rejection-assist`, {
      method: 'POST',
      body: { rejection_reason: rejectionReason, manufacturer_response_date: manufacturerResponseDate || null },
    }),
  deleteClaim: (claimId) => request(`/api/claim/${encodeURIComponent(claimId)}`, { method: 'DELETE' }),
};
