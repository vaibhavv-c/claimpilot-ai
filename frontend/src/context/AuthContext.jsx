import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, bumpAuthEpoch, getCsrfToken, setCsrfToken, setUnauthorizedHandler } from '../services/api';
import { broadcastAuthEvent, subscribeAuthEvents } from '../utils/authSync';
import { useTheme } from './ThemeContext';

const AuthContext = createContext(null);

const SESSION_ENDED_MESSAGE = 'Your session has ended. Please sign in again to continue.';

export function AuthProvider({ children }) {
  const { setTheme } = useTheme();
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [sessionMessage, setSessionMessage] = useState(null);

  const authSeqRef = useRef(0);
  const wasAuthenticatedRef = useRef(false);
  const lastRevalidateRef = useRef(0);
  const sessionEndedNotifiedRef = useRef(false);
  const hydrateInFlightRef = useRef(null);

  const clearLocalSession = useCallback(({ showEndedMessage = false } = {}) => {
    authSeqRef.current += 1;
    hydrateInFlightRef.current = null;
    bumpAuthEpoch(); // abort pending authenticated requests and invalidate stale epochs
    setCsrfToken(null);
    setUser(null);
    // Notify same-tab contexts (e.g. ClaimContext) to wipe stale user-scoped workflow state
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new Event('cp_local_auth_reset'));
    }
    if (showEndedMessage && wasAuthenticatedRef.current && !sessionEndedNotifiedRef.current) {
      sessionEndedNotifiedRef.current = true;
      setSessionMessage(SESSION_ENDED_MESSAGE);
    }
    wasAuthenticatedRef.current = false;
  }, []);

  const hydrateSession = useCallback(({ silent = false } = {}) => {
    if (hydrateInFlightRef.current) return hydrateInFlightRef.current;
    const seq = ++authSeqRef.current;
    const promise = (async () => {
      try {
        const me = await api.getMe();
        if (seq !== authSeqRef.current) return null;
        setCsrfToken(me.csrf_token);
        setUser(me);
        wasAuthenticatedRef.current = true;
        sessionEndedNotifiedRef.current = false;
        setSessionMessage(null);
        if (me.theme_preference) {
          setTheme(me.theme_preference);
        }
        return me;
      } catch {
        if (seq !== authSeqRef.current) return null;
        const shouldNotify = silent && wasAuthenticatedRef.current;
        clearLocalSession({ showEndedMessage: shouldNotify });
        return null;
      } finally {
        if (hydrateInFlightRef.current === promise) {
          hydrateInFlightRef.current = null;
        }
        if (seq === authSeqRef.current) {
          setChecking(false);
        }
      }
    })();
    hydrateInFlightRef.current = promise;
    return promise;
  }, [clearLocalSession, setTheme]);

  // Initial session hydration
  useEffect(() => {
    hydrateSession({ silent: false });
  }, [hydrateSession]);

  // Register global 401 handler so expired sessions end cleanly once across the app
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!wasAuthenticatedRef.current) return;
      clearLocalSession({ showEndedMessage: true });
      broadcastAuthEvent('session_expired');
    });
    return () => setUnauthorizedHandler(null);
  }, [clearLocalSession]);

  // Cross-tab logout / login / session_expired sync
  useEffect(() => {
    return subscribeAuthEvents((ev) => {
      if (ev.type === 'logout' || ev.type === 'session_expired') {
        clearLocalSession({ showEndedMessage: true });
      } else if (ev.type === 'login') {
        // Another tab signed in; silently revalidate to pick up the shared cookie
        hydrateSession({ silent: false });
      }
    });
  }, [clearLocalSession, hydrateSession]);

  // Revalidate session when returning to a background tab (throttled to avoid request spam)
  useEffect(() => {
    const onVisibility = () => {
      if (document.visibilityState !== 'visible') return;
      if (!wasAuthenticatedRef.current) return;
      const now = Date.now();
      if (now - lastRevalidateRef.current < 15000) return;
      lastRevalidateRef.current = now;
      hydrateSession({ silent: true });
    };
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, [hydrateSession]);

  const login = useCallback(
    async ({ email, password, remember_me }) => {
      const seq = ++authSeqRef.current;
      const me = await api.login({ email, password, remember_me });
      if (seq !== authSeqRef.current) return me;
      setCsrfToken(me.csrf_token);
      setUser(me);
      wasAuthenticatedRef.current = true;
      sessionEndedNotifiedRef.current = false;
      setSessionMessage(null);
      if (me.theme_preference) setTheme(me.theme_preference);
      broadcastAuthEvent('login');
      return me;
    },
    [setTheme]
  );

  const register = useCallback(async (payload) => {
    const seq = ++authSeqRef.current;
    const me = await api.register(payload);
    if (seq !== authSeqRef.current) return me;
    setCsrfToken(me.csrf_token);
    setUser(me);
    wasAuthenticatedRef.current = true;
    sessionEndedNotifiedRef.current = false;
    setSessionMessage(null);
    broadcastAuthEvent('login');
    return me;
  }, []);

  const loginWithGoogle = useCallback(
    async ({ credential, remember_me = false, privacy_acknowledged = true }) => {
      const seq = ++authSeqRef.current;
      const me = await api.googleAuth({ credential, remember_me, privacy_acknowledged });
      if (seq !== authSeqRef.current) return me;
      setCsrfToken(me.csrf_token);
      setUser(me);
      wasAuthenticatedRef.current = true;
      sessionEndedNotifiedRef.current = false;
      setSessionMessage(null);
      if (me.theme_preference) setTheme(me.theme_preference);
      broadcastAuthEvent('login');
      return me;
    },
    [setTheme]
  );

  const linkGoogleAccount = useCallback(async ({ credential, current_password }) => {
    const seq = ++authSeqRef.current;
    const updated = await api.linkGoogleAccount({ credential, current_password });
    if (seq !== authSeqRef.current) return updated;
    setCsrfToken(updated.csrf_token);
    setUser(updated);
    return updated;
  }, []);

  const unlinkGoogleAccount = useCallback(async ({ current_password }) => {
    const seq = ++authSeqRef.current;
    const updated = await api.unlinkGoogleAccount({ current_password });
    if (seq !== authSeqRef.current) return updated;
    setCsrfToken(updated.csrf_token);
    setUser(updated);
    return updated;
  }, []);

  const logout = useCallback(async () => {
    // Snapshot CSRF so server-side session revocation passes CSRF verification
    // while local auth state is cleared and pending requests are aborted immediately.
    const csrfSnapshot = getCsrfToken();
    clearLocalSession({ showEndedMessage: false });
    broadcastAuthEvent('logout');
    try {
      await api.logout(csrfSnapshot);
    } catch {
      // ignore if session already expired/revoked
    }
  }, [clearLocalSession]);

  const updateProfile = useCallback(
    async (payload) => {
      const seq = ++authSeqRef.current;
      const updated = await api.updateProfile(payload);
      if (seq !== authSeqRef.current) return updated;
      setCsrfToken(updated.csrf_token);
      setUser(updated);
      if (updated.theme_preference) setTheme(updated.theme_preference);
      return updated;
    },
    [setTheme]
  );

  const clearSessionMessage = useCallback(() => {
    setSessionMessage(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        checking,
        sessionMessage,
        clearSessionMessage,
        login,
        register,
        loginWithGoogle,
        linkGoogleAccount,
        unlinkGoogleAccount,
        logout,
        updateProfile,
        refreshUser: () => hydrateSession({ silent: true }),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
