/**
 * Cross-tab authentication state synchronization.
 * Sends ONLY non-sensitive event markers (`logout`, `login`, `session_expired`) —
 * NEVER broadcasts tokens, cookies, passwords, or personal user information.
 */
const CHANNEL_NAME = 'cp_auth_sync';
const STORAGE_KEY = 'cp_auth_event';

const TAB_ID =
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `tab_${Math.random().toString(36).slice(2)}_${Date.now()}`;

let _channel = null;

function getChannel() {
  if (typeof window === 'undefined' || typeof BroadcastChannel === 'undefined') return null;
  if (!_channel) {
    try {
      _channel = new BroadcastChannel(CHANNEL_NAME);
    } catch {
      return null;
    }
  }
  return _channel;
}

export function broadcastAuthEvent(type) {
  const event = {
    type,
    tabId: TAB_ID,
    ts: Date.now(),
    nonce: Math.random().toString(36).slice(2, 9),
  };

  const ch = getChannel();
  if (ch) {
    try {
      ch.postMessage(event);
    } catch {
      // fall through to storage event
    }
  }

  try {
    // Write unique nonce so identical consecutive events still fire `storage`
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(event));
  } catch {
    // ignore storage restrictions
  }
}

export function subscribeAuthEvents(onEvent) {
  if (typeof window === 'undefined') return () => {};

  const seen = new Set();
  const handle = (payload) => {
    if (!payload || typeof payload !== 'object') return;
    if (payload.tabId === TAB_ID) return; // ignore our own broadcast
    const key = `${payload.ts}:${payload.nonce || payload.type}`;
    if (seen.has(key)) return;
    seen.add(key);
    if (seen.size > 40) {
      const first = seen.values().next().value;
      seen.delete(first);
    }
    if (payload.type === 'logout' || payload.type === 'login' || payload.type === 'session_expired') {
      onEvent(payload);
    }
  };

  const ch = getChannel();
  const onMsg = (ev) => handle(ev.data);
  if (ch) {
    ch.addEventListener('message', onMsg);
  }

  const onStorage = (ev) => {
    if (ev.key !== STORAGE_KEY || !ev.newValue) return;
    try {
      handle(JSON.parse(ev.newValue));
    } catch {
      // ignore malformed payloads
    }
  };
  window.addEventListener('storage', onStorage);

  return () => {
    if (ch) {
      ch.removeEventListener('message', onMsg);
    }
    window.removeEventListener('storage', onStorage);
  };
}
