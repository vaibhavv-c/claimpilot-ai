import { useEffect, useRef, useState } from 'react';
import { useTheme } from '../../context/ThemeContext';

const GSI_SCRIPT_SRC = 'https://accounts.google.com/gsi/client';
const GOOGLE_CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim();

let _gsiLoadPromise = null;

function loadGoogleIdentityScript() {
  if (typeof window === 'undefined') return Promise.reject(new Error('No window'));
  if (window.google?.accounts?.id) return Promise.resolve();
  if (_gsiLoadPromise) return _gsiLoadPromise;
  _gsiLoadPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${GSI_SCRIPT_SRC}"]`);
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error('Google Sign-In failed to load.')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = GSI_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      _gsiLoadPromise = null;
      reject(new Error('Unable to load Google Sign-In right now.'));
    };
    document.head.appendChild(script);
  });
  return _gsiLoadPromise;
}

export function GoogleSignInButton({
  onCredential,
  onError,
  disabled = false,
  text = 'continue_with',
  label = 'Continue with Google',
}) {
  const { resolved } = useTheme();
  const containerRef = useRef(null);
  const inFlightRef = useRef(false);
  const onCredentialRef = useRef(onCredential);
  const onErrorRef = useRef(onError);
  const [status, setStatus] = useState(GOOGLE_CLIENT_ID ? 'loading' : 'unconfigured');

  useEffect(() => {
    onCredentialRef.current = onCredential;
    onErrorRef.current = onError;
  }, [onCredential, onError]);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) {
      setStatus('unconfigured');
      return;
    }
    let cancelled = false;
    setStatus('loading');
    loadGoogleIdentityScript()
      .then(() => {
        if (cancelled || !containerRef.current || !window.google?.accounts?.id) return;
        containerRef.current.innerHTML = '';
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async (response) => {
            if (!response?.credential || inFlightRef.current) return;
            inFlightRef.current = true;
            try {
              await onCredentialRef.current?.(response.credential);
            } catch (err) {
              onErrorRef.current?.(err?.message || 'Google sign-in failed. Please try again.');
            } finally {
              inFlightRef.current = false;
            }
          },
          auto_select: false,
          cancel_on_tap_outside: true,
        });
        window.google.accounts.id.renderButton(containerRef.current, {
          type: 'standard',
          theme: resolved === 'dark' ? 'filled_black' : 'outline',
          size: 'large',
          text,
          shape: 'rectangular',
          logo_alignment: 'left',
          width: Math.min(340, containerRef.current.parentElement?.clientWidth || 320),
        });
        setStatus('ready');
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus('error');
          onErrorRef.current?.(err.message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [resolved, text]);

  if (status === 'unconfigured') {
    return null;
  }

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        width: '100%',
        opacity: disabled ? 0.6 : 1,
        pointerEvents: disabled ? 'none' : 'auto',
      }}
      aria-label={label}
    >
      <div
        ref={containerRef}
        style={{
          display: 'flex',
          justifyContent: 'center',
          width: '100%',
          minHeight: status === 'loading' ? 40 : undefined,
        }}
      />
      {status === 'loading' && (
        <span className="text-muted text-sm" style={{ marginTop: 4 }}>Loading Google Sign-In...</span>
      )}
      {status === 'error' && (
        <span className="text-muted text-sm" style={{ marginTop: 4 }}>
          Google Sign-In is temporarily unavailable. Use email and password instead.
        </span>
      )}
    </div>
  );
}

export const isGoogleClientConfigured = Boolean(GOOGLE_CLIENT_ID);
