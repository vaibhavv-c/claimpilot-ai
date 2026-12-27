export const ALLOWED_EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png'];
export const ALLOWED_MIME_TYPES = ['application/pdf', 'image/jpeg', 'image/png'];
export const MAX_UPLOAD_MB = 10;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateInvoiceFileClient(file) {
  if (!file) {
    return 'Please select an invoice file to upload.';
  }
  const lowerName = (file.name || '').toLowerCase();
  const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  const hasValidMime = !file.type || ALLOWED_MIME_TYPES.includes(file.type.toLowerCase());
  if (!hasValidExt || !hasValidMime) {
    return 'Unsupported file format. Please upload a PDF, JPG, JPEG, or PNG invoice.';
  }
  if (file.size === 0) {
    return 'The selected file is empty. Please choose a valid invoice.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return `File is too large (${formatBytes(file.size)}). Maximum allowed size is ${MAX_UPLOAD_MB} MB.`;
  }
  return null;
}

export function formatReportAsText(report) {
  if (!report) return '';
  const inv = report.product_details || {};
  const w = report.warranty_validity || {};
  const el = report.preliminary_eligibility || {};
  const lines = [
    'CLAIMPILOT AI — PRELIMINARY WARRANTY CLAIM REPORT',
    `Claim Reference: ${report.claim_reference}`,
    `Report Generated: ${report.report_generated_date}`,
    report.is_demo ? 'MODE: DEMO MODE (synthetic fixtures — not live official policy research)' : '',
    '',
    '1. PRODUCT & PURCHASE DETAILS',
    `- Product: ${inv.product_name || 'Not confirmed'}`,
    `- Brand: ${inv.brand || 'Not confirmed'}`,
    `- Model Number: ${inv.model_number || 'Not confirmed'}`,
    `- Purchase Date: ${inv.purchase_date || 'Not confirmed'}`,
    `- Purchase Price: ${inv.purchase_price != null ? `${inv.currency ? inv.currency + ' ' : ''}${inv.purchase_price}` : 'Not confirmed'}`,
    `- Seller: ${inv.seller_name || 'Not confirmed'}`,
    `- Invoice Number: ${inv.invoice_number || 'Not confirmed'}`,
    `- Printed Warranty Text: ${inv.warranty_information || 'None detected'}`,
    '',
    '2. REPORTED ISSUE',
    `- Description: ${report.reported_issue?.description || ''}`,
    `- Issue Started: ${report.reported_issue?.issue_start_date || 'Not specified'}`,
    `- Physical Damage: ${report.reported_issue?.physical_damage || 'unknown'}`,
    `- Liquid Damage: ${report.reported_issue?.liquid_damage || 'unknown'}`,
    `- Previous Repair: ${report.reported_issue?.previous_repair || 'unknown'}`,
    `- Modifications: ${report.reported_issue?.modifications || 'unknown'}`,
    '',
    '3. WARRANTY VALIDITY CALCULATION',
    `- Status: ${w.status || 'Unknown'}${w.is_provisional ? ' (Provisional)' : ''}`,
    `- Start Date: ${w.start_date || 'Unknown'}`,
    `- Duration: ${w.duration_label || 'Unknown'}`,
    `- Calculated End Date: ${w.end_date || 'Unknown'}`,
    w.days_remaining != null ? `- Days Remaining: ${w.days_remaining}` : '',
    w.days_expired != null ? `- Days Expired: ${w.days_expired}` : '',
    '',
    '4. PRELIMINARY ELIGIBILITY ASSESSMENT',
    `- Outcome: ${el.status || 'INSUFFICIENT_INFORMATION'}`,
    `- Summary: ${el.summary || ''}`,
    `- Reasoning: ${el.reasoning || ''}`,
    '',
    '5. SUPPORTING SOURCES',
    ...(report.source_urls || []).map(
      (s) => `- [${s.source_id}] ${s.title} (${s.verification_status}) — ${s.url}`
    ),
    '',
    '6. POTENTIAL EXCLUSIONS',
    ...(report.potential_exclusions || []).map((x) => `- ${x.statement}`),
    '',
    '7. MISSING INFORMATION',
    ...(report.missing_information || []).map((m) => `- ${m}`),
    '',
    '8. RECOMMENDED NEXT STEPS',
    ...(report.recommended_next_steps || []).map((step, i) => `${i + 1}. ${step}`),
    '',
    'DISCLAIMER',
    report.disclaimer || '',
  ];
  return lines.filter((l) => l !== undefined).join('\n');
}

export function isSafeExternalUrl(url) {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'https:' || parsed.protocol === 'http:';
  } catch {
    return false;
  }
}

export async function copyToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  document.execCommand('copy');
  document.body.removeChild(ta);
}
