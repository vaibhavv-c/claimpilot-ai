import { isSafeExternalUrl } from './formatters';

export function getCleanDomain(url, fallbackDomain = '') {
  if (fallbackDomain) {
    return String(fallbackDomain).replace(/^www\./i, '').trim();
  }
  try {
    const parsed = new URL(String(url || '').trim());
    return parsed.hostname.replace(/^www\./i, '');
  } catch {
    return '';
  }
}

export function formatSourceTitle(rawTitle, url, domain = '') {
  const cleanDomain = getCleanDomain(url, domain) || 'Source';
  const t = String(rawTitle || '').replace(/\s+/g, ' ').trim();

  const looksLikeUrl =
    !t ||
    /^https?:\/\//i.test(t) ||
    /^www\./i.test(t) ||
    (t.length > 40 && t.includes('/') && !t.includes(' '));

  if (!looksLikeUrl) {
    return t.length > 140 ? `${t.slice(0, 140)}…` : t;
  }

  try {
    const parsed = new URL(String(url || '').trim());
    const lastSeg = parsed.pathname.split('/').filter(Boolean).pop() || '';
    if (lastSeg.length > 3 && /[._-]/.test(lastSeg)) {
      const pretty = lastSeg
        .replace(/\.(pdf|html?|aspx?|php)$/i, '')
        .replace(/[-_]+/g, ' ')
        .trim();
      if (pretty.length >= 4 && !/^\d+$/.test(pretty)) {
        const acronyms = new Set(['jbl', 'lg', 'hp', 'tv', 'ac', 'usb', 'pdf', 'led', 'oled', 'qled', 'in', 'us', 'uk']);
        return pretty
          .split(/\s+/)
          .map((w) => (acronyms.has(w.toLowerCase()) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1)))
          .join(' ')
          .slice(0, 100);
      }
    }
  } catch {
    // ignore invalid URL
  }

  const base = cleanDomain.split('.')[0] || 'Source';
  const nice = base.length <= 3 ? base.toUpperCase() : base.charAt(0).toUpperCase() + base.slice(1);
  return /warranty|support|service/i.test(String(url || ''))
    ? `${nice} Support & Warranty`
    : cleanDomain;
}

export function getSafeSourceHref(url) {
  return isSafeExternalUrl(url) ? String(url).trim() : null;
}
