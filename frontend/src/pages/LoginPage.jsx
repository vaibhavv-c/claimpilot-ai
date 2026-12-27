import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, Loader2 } from 'lucide-react';
import { Logo } from '../components/common/Logo';
import { ThemeToggle } from '../components/common/ThemeToggle';
import { GoogleSignInButton, isGoogleClientConfigured } from '../components/common/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useDocumentMeta } from '../hooks/useDocumentMeta';

export function LoginPage() {
  useDocumentMeta({ title: 'Sign in', description: 'Sign in to ClaimPilot AI.', noindex: true });
  const { login, loginWithGoogle, sessionMessage, clearSessionMessage } = useAuth();
  const { resolved } = useTheme();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [slowHint, setSlowHint] = useState(false);

  // Prefetch dashboard bundle while user is on login page to eliminate post-login waterfall
  useEffect(() => {
    const t = window.setTimeout(() => {
      import('./UserDashboardPage').catch(() => {});
    }, 300);
    return () => window.clearTimeout(t);
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setSlowHint(false);
    clearSessionMessage();
    setSubmitting(true);
    const hintTimer = window.setTimeout(() => setSlowHint(true), 2500);
    try {
      await login({ email: email.trim(), password, remember_me: rememberMe });
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Incorrect email or password.');
    } finally {
      window.clearTimeout(hintTimer);
      setSlowHint(false);
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-viewport">
      <div className="auth-topbar">
        <Link to="/" style={{ textDecoration: 'none' }} aria-label="ClaimPilot AI Home">
          <Logo dark={resolved === 'dark'} size={28} />
        </Link>
        <ThemeToggle />
      </div>

      <form className="auth-card" onSubmit={handleSubmit}>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', gap: 10 }}>
          <Logo dark={resolved === 'dark'} size={34} />
          <div>
            <h1 style={{ fontSize: '1.45rem', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>Welcome back</h1>
            <p className="text-muted text-sm mt-2">Sign in to your ClaimPilot workspace.</p>
          </div>
        </div>

        {sessionMessage && !error && (
          <div className="alert alert-warning" role="status">
            <AlertCircle size={17} className="alert-icon" aria-hidden="true" />
            <div className="alert-content">{sessionMessage}</div>
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={17} className="alert-icon" aria-hidden="true" />
            <div className="alert-content">{error}</div>
          </div>
        )}

        <div className="field">
          <label htmlFor="login-email" className="field-label">Email address</label>
          <input
            id="login-email"
            name="email"
            type="email"
            className="input"
            autoComplete="email"
            inputMode="email"
            autoCapitalize="none"
            spellCheck={false}
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
        </div>

        <div className="field">
          <label htmlFor="login-password" className="field-label">Password</label>
          <div className="auth-pw-wrap">
            <input
              id="login-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              className="input"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              style={{ paddingRight: 42 }}
            />
            <button
              type="button"
              className="auth-pw-btn"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
        </div>

        <label htmlFor="login-remember" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: '0.86rem', cursor: 'pointer' }}>
          <input id="login-remember" type="checkbox" checked={rememberMe} onChange={(e) => setRememberMe(e.target.checked)} />
          <span>Remember me (14 days)</span>
        </label>

        <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
          {submitting ? <><Loader2 size={16} style={{ animation: 'spin 0.9s linear infinite' }} /> Signing in...</> : 'Sign in'}
        </button>

        {slowHint && submitting && (
          <p className="text-muted text-sm" role="status" style={{ textAlign: 'center', marginTop: -4 }}>
            Connecting to the server — free-tier cold starts can take a few extra seconds…
          </p>
        )}

        {isGoogleClientConfigured && (
          <>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--text-muted)', fontSize: '0.8rem' }}>
              <span style={{ flex: 1, height: 1, background: 'var(--border)' }} aria-hidden="true" />
              <span>or</span>
              <span style={{ flex: 1, height: 1, background: 'var(--border)' }} aria-hidden="true" />
            </div>
            <GoogleSignInButton
              text="continue_with"
              disabled={submitting}
              onCredential={async (credential) => {
                setError(null);
                clearSessionMessage();
                setSubmitting(true);
                try {
                  await loginWithGoogle({ credential, remember_me: rememberMe });
                  navigate('/dashboard');
                } catch (err) {
                  setError(err.message || 'Google sign-in failed.');
                } finally {
                  setSubmitting(false);
                }
              }}
              onError={(msg) => setError(msg)}
            />
          </>
        )}

        <div className="stack-sm text-sm text-muted" style={{ textAlign: 'center', marginTop: 4 }}>
          <div>No account? <Link to="/register" style={{ fontWeight: 600, color: 'var(--accent-secondary-text)' }}>Create account</Link></div>
          <div><Link to="/guest" style={{ fontWeight: 500 }}>Continue as Guest</Link></div>
        </div>
      </form>
    </div>
  );
}
