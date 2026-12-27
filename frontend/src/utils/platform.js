/**
 * Operating-system-aware keyboard shortcut helpers.
 * Displays ⌘ K on macOS and Ctrl K on Windows/Linux.
 */
export function isMacPlatform() {
  if (typeof navigator === 'undefined') return false;
  const uaDataPlatform = navigator.userAgentData?.platform;
  if (typeof uaDataPlatform === 'string' && uaDataPlatform.length > 0) {
    return /mac/i.test(uaDataPlatform);
  }
  const fallback = navigator.platform || navigator.userAgent || '';
  return /mac|iphone|ipad|ipod/i.test(fallback);
}

export function getCommandShortcutLabel() {
  return isMacPlatform() ? '⌘ K' : 'Ctrl K';
}

export function isTouchOnlyDevice() {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(hover: none) and (pointer: coarse)').matches;
}
