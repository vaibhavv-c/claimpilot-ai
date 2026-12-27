import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Circle, Eye, EyeOff, Loader2 } from 'lucide-react';
import { Logo } from '../components/common/Logo';
import { ThemeToggle } from '../components/common/ThemeToggle';
import { GoogleSignInButton, isGoogleClientConfigured } from '../components/common/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useDocumentMeta } from '../hooks/useDocumentMeta';

function getStrength(pw) {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw) || pw.length >= 12) score += 1;
  if (score <= 1) return { label: 'Weak', color: 'var(--error)' };
  if (score <= 2) return { label: 'Fair', color: 'var(--warning)' };
  if (score === 3) return { label: 'Good', color: 'var(--info)' };
  return { label: 'Strong', color: 'var(--success)' };
}

export function RegisterPage() {
  useDocumentMeta({ title: 'Create account', description: 'Register for ClaimPilot AI.', noindex: true });
  const { register, loginWithGoogle } = useAuth();
  const { resolved } = useTheme();
  const navigate = useNavigate();

  // Separate primitive states avoid unnecessary cross-field churn while typing email
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [privacyAcknowledged, setPrivacyAcknowledged] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const hasMinLen = password.length >= 8;
  const hasLetter = /[A-Za-z]/.test(password);
  const hasNumber = /\d/.test(password);
  const strength = password ? getStrength(password) : null;
  const confirmMismatch = confirmPassword.length > 0 && password !== confirmPassword;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }
    if (!hasMinLen || !hasLetter || !hasNumber) {
      setError('Password must be at least 8 characters and include at least one letter and one number.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (!privacyAcknowledged) {
      setError('Please acknowledge the Privacy Policy.');
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: trimmedEmail,
        password,
        confirm_password: confirmPassword,
        country: 'India',
        privacy_acknowledged: privacyAcknowledged,
      });
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Registration failed.');
    } finally {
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

      <form className="auth-card" onSubmit={handleSubmit} noValidate>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', gap: 8 }}>
          <Logo dark={resolved === 'dark'} size={34} />
          <h1 style={{ fontSize: '1.4rem', fontWeight: 700, letterSpacing: 'var(--tracking-snug)' }}>Create account</h1>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={17} className="alert-icon" aria-hidden="true" />
            <div className="alert-content">{error}</div>
          </div>
        )}

        <div className="field">
          <label htmlFor="reg-full-name" className="field-label">Full name</label>
          <input
            id="reg-full-name"
            name="full_name"
            type="text"
            className="input"
            autoComplete="name"
            required
            minLength={2}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Your name"
          />
        </div>

        <div className="field">
          <label htmlFor="reg-email" className="field-label">Email address</label>
          <input
            id="reg-email"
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
          <label htmlFor="reg-password" className="field-label">
            <span>Password</span>
            {strength && <span style={{ fontSize: 12, color: strength.color }}>{strength.label}</span>}
          </label>
          <div className="auth-pw-wrap">
            <input
              id="reg-password"
              name="password"
              type={showPw ? 'text' : 'password'}
              className="input"
              autoComplete="new-password"
              required
              minLength={8}
              aria-describedby="reg-pw-rules"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password"
              style={{ paddingRight: 42 }}
            />
            <button
              type="button"
              className="auth-pw-btn"
              onClick={() => setShowPw((v) => !v)}
              aria-label={showPw ? 'Hide password' : 'Show password'}
            >
              {showPw ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
          <div id="reg-pw-rules" className="pw-rules">
            <span style={{ fontWeight: 500 }}>Password must include at least one letter and one number.</span>
            <span className={`pw-rule-item ${hasMinLen ? 'met' : ''}`}>
              {hasMinLen ? <CheckCircle2 size={13} aria-hidden="true" /> : <Circle size={13} aria-hidden="true" />}
              At least 8 characters
            </span>
            <span className={`pw-rule-item ${hasLetter && hasNumber ? 'met' : ''}`}>
              {hasLetter && hasNumber ? <CheckCircle2 size={13} aria-hidden="true" /> : <Circle size={13} aria-hidden="true" />}
              At least one letter and one number
            </span>
          </div>
        </div>

        <div className="field">
          <label htmlFor="reg-confirm-password" className="field-label">Confirm password</label>
          <input
            id="reg-confirm-password"
            name="confirm_password"
            type={showPw ? 'text' : 'password'}
            className="input"
            autoComplete="new-password"
            required
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Re-enter password"
          />
          {confirmMismatch && (
            <span className="field-hint" style={{ color: 'var(--error)' }} role="alert">
              Passwords do not match.
            </span>
          )}
        </div>

        <label htmlFor="reg-privacy" style={{ display: 'flex', alignItems: 'flex-start', gap: 9, fontSize: '0.84rem', cursor: 'pointer' }}>
          <input
            id="reg-privacy"
            type="checkbox"
            checked={privacyAcknowledged}
            onChange={(e) => setPrivacyAcknowledged(e.target.checked)}
            style={{ marginTop: 3 }}
          />
          <span className="text-muted">
            I acknowledge the <Link to="/privacy" style={{ textDecoration: 'underline', color: 'var(--text)' }}>Privacy Policy</Link>.
          </span>
        </label>

        <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
          {submitting ? <><Loader2 size={16} style={{ animation: 'spin 0.9s linear infinite' }} /> Creating...</> : 'Create account'}
        </button>

        {isGoogleClientConfigured && (
          <>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--text-muted)', fontSize: '0.8rem' }}>
              <span style={{ flex: 1, height: 1, background: 'var(--border)' }} aria-hidden="true" />
              <span>or</span>
              <span style={{ flex: 1, height: 1, background: 'var(--border)' }} aria-hidden="true" />
            </div>
            <GoogleSignInButton
              text="signup_with"
              disabled={submitting}
              onCredential={async (credential) => {
                setError(null);
                setSubmitting(true);
                try {
                  await loginWithGoogle({
                    credential,
                    remember_me: false,
                    privacy_acknowledged: true,
                  });
                  navigate('/dashboard');
                } catch (err) {
                  setError(err.message || 'Google sign-up failed.');
                } finally {
                  setSubmitting(false);
                }
              }}
              onError={(msg) => setError(msg)}
            />
            <p className="text-muted" style={{ fontSize: '0.75rem', textAlign: 'center' }}>
              By continuing with Google, you acknowledge our <Link to="/privacy" style={{ textDecoration: 'underline' }}>Privacy Policy</Link>.
            </p>
          </>
        )}

        <div className="text-sm text-muted" style={{ textAlign: 'center' }}>
          Already have an account? <Link to="/login" style={{ fontWeight: 600, color: 'var(--accent-secondary-text)' }}>Sign in</Link>
        </div>
      </form>
    </div>
  );
}
