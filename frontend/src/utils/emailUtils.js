/**
 * Safe mailto, Gmail compose, and .eml draft helpers.
 * Prevents header injection (strips CR/LF from headers), preserves line breaks,
 * validates recipient email, and warns if a mailto URL exceeds safe length limits.
 */
const MAX_MAILTO_LENGTH = 1800;

function stripHeaderControls(value) {
  return String(value || '').replace(/[\r\n]+/g, ' ').trim();
}

export function isValidEmailRecipient(email) {
  const clean = stripHeaderControls(email);
  if (!clean) return false;
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(clean);
}

export function buildMailtoLaunch({ recipient = '', subject = '', body = '' }) {
  const cleanRecipient = isValidEmailRecipient(recipient) ? stripHeaderControls(recipient) : '';
  const cleanSubject = stripHeaderControls(subject);
  const normalizedBody = String(body || '').replace(/\r?\n/g, '\r\n');

  const query = [
    cleanSubject ? `subject=${encodeURIComponent(cleanSubject)}` : '',
    normalizedBody ? `body=${encodeURIComponent(normalizedBody)}` : '',
  ]
    .filter(Boolean)
    .join('&');

  const url = `mailto:${encodeURIComponent(cleanRecipient)}${query ? `?${query}` : ''}`;
  const isTooLong = url.length > MAX_MAILTO_LENGTH;
  return {
    url: isTooLong ? `mailto:${encodeURIComponent(cleanRecipient)}${cleanSubject ? `?subject=${encodeURIComponent(cleanSubject)}` : ''}` : url,
    isTooLong,
    recipientValid: !recipient || isValidEmailRecipient(recipient),
  };
}

export function buildGmailComposeUrl({ recipient = '', subject = '', body = '' }) {
  const cleanRecipient = isValidEmailRecipient(recipient) ? stripHeaderControls(recipient) : '';
  const cleanSubject = stripHeaderControls(subject);
  const params = new URLSearchParams({
    view: 'cm',
    fs: '1',
  });
  if (cleanRecipient) params.set('to', cleanRecipient);
  if (cleanSubject) params.set('su', cleanSubject);
  if (body) params.set('body', String(body).slice(0, 1400));
  return `https://mail.google.com/mail/?${params.toString()}`;
}

export function downloadEmlDraft({ recipient = '', subject = '', body = '', filename = 'warranty_claim_draft.eml' }) {
  const cleanRecipient = isValidEmailRecipient(recipient) ? stripHeaderControls(recipient) : '';
  const cleanSubject = stripHeaderControls(subject);
  const headers = [
    cleanRecipient ? `To: ${cleanRecipient}` : '',
    `Subject: ${cleanSubject || 'Warranty Claim Request'}`,
    'X-Unsent: 1',
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
  ].filter(Boolean);
  const emlContent = `${headers.join('\r\n')}\r\n\r\n${String(body || '').replace(/\r?\n/g, '\r\n')}`;
  const blob = new Blob([emlContent], { type: 'message/rfc822' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.setTimeout(() => URL.revokeObjectURL(url), 500);
}
