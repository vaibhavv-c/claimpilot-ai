import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Download, Trash2, Unlink } from 'lucide-react';
import { ConfirmModal } from '../components/common/ConfirmModal';
import { GoogleSignInButton, isGoogleClientConfigured } from '../components/common/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { api } from '../services/api';

export function SettingsPage() {
  const { user, updateProfile, linkGoogleAccount, unlinkGoogleAccount, logout } = useAuth();
  const [linkPassword, setLinkPassword] = useState('');
  const [linkError, setLinkError] = useState(null);
  const [linkConflict, setLinkConflict] = useState(false);
  const [linkSuccess, setLinkSuccess] = useState('');
  const [googleBtnKey, setGoogleBtnKey] = useState(0);
  const [unlinkPassword, setUnlinkPassword] = useState('');
  const [unlinkBusy, setUnlinkBusy] = useState(false);
  const [showUnlinkConfirm, setShowUnlinkConfirm] = useState(false);
  const [showSignOutSwitchConfirm, setShowSignOutSwitchConfirm] = useState(false);
  const { preference, setTheme } = useTheme();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
    country: user?.country || 'India',
    theme_preference: user?.theme_preference || preference,
  });
  const [saved, setSaved] = useState(false);
  const [showDelete, setShowDelete] = useState(false);

  const hasLocalPassword = user?.auth_provider !== 'google';
  const canUnlinkGoogle = Boolean(user?.google_linked) && user?.auth_provider === 'both';

  const handleSave = async (e) => {
    e.preventDefault();
    await updateProfile(form);
    setTheme(form.theme_preference);
    setSaved(true);
    notify('Preferences saved');
    setTimeout(() => setSaved(false), 2200);
  };

  const handleExport = async () => {
    const data = await api.exportData();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'claimpilot_account_export.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDeleteAccount = async () => {
    await api.deleteAccount();
    await logout();
    navigate('/');
  };

  const handleConfirmUnlink = async () => {
    setShowUnlinkConfirm(false);
    setLinkError(null);
    setLinkSuccess('');
    setUnlinkBusy(true);
    try {
      await unlinkGoogleAccount({ current_password: unlinkPassword });
      setUnlinkPassword('');
      setLinkSuccess('Google Sign-In has been disconnected. You can continue signing in with your email and password.');
      notify('Google account disconnected');
    } catch (err) {
      setLinkError(err.message || 'Could not disconnect Google account.');
    } finally {
      setUnlinkBusy(false);
    }
  };

  const handleConfirmSignOutToGoogle = async () => {
    setShowSignOutSwitchConfirm(false);
    await logout();
    navigate('/login');
  };

  return (
    <div className="stack-lg fade-in">
      <form className="card stack-md" onSubmit={handleSave}>
        <h2 className="card-title">Profile &amp; Theme Preferences</h2>
        <div className="form-grid">
          <label className="field"><span className="field-label">Full name</span><input className="input" required value={form.full_name} onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))} /></label>
          <label className="field"><span className="field-label">Email address</span><input className="input" disabled value={user?.email || ''} /></label>
          <label className="field"><span className="field-label">Contact number</span><input className="input" value={form.phone} onChange={(e) => setForm((p) => ({ ...p, phone: e.target.value }))} /></label>
          <label className="field"><span className="field-label">Country / region</span><input className="input" value={form.country} onChange={(e) => setForm((p) => ({ ...p, country: e.target.value }))} /></label>
          <label className="field">
            <span className="field-label">Theme preference</span>
            <select
              className="select"
              value={form.theme_preference}
              onChange={(e) => {
                const v = e.target.value;
                setForm((p) => ({ ...p, theme_preference: v }));
                setTheme(v);
              }}
            >
              <option value="system">Match system theme</option>
              <option value="light">Light mode</option>
              <option value="dark">Dark mode</option>
            </select>
          </label>
        </div>
        <div className="inline-actions">
          <button type="submit" className="btn btn-primary btn-sm">Save Preferences</button>
          {saved && <span className="badge badge-success"><CheckCircle2 size={13} /> Saved</span>}
        </div>
      </form>

      <div className="card stack-md">
        <div>
          <h3 className="card-title">Connected Sign-In Methods</h3>
          <p className="text-muted text-sm">Manage how you sign in to this ClaimPilot account.</p>
        </div>

        <div className="stack-sm">
          <div className="card-subtle inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
            <div className="text-sm">
              <strong>Email &amp; Password</strong>
              <div className="text-muted">
                {hasLocalPassword
                  ? `Password sign-in available for ${user?.email || 'your account'}`
                  : `No local password configured (${user?.email || 'Google-only account'})`}
              </div>
            </div>
            <span className={`badge ${hasLocalPassword ? 'badge-success' : 'badge-neutral'}`}>
              {hasLocalPassword ? 'Available' : 'Not set'}
            </span>
          </div>

          <div className="card-subtle inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
            <div className="text-sm">
              <strong>Google Sign-In</strong>
              <div className="text-muted">
                {user?.google_linked
                  ? 'Connected to this ClaimPilot account'
                  : 'Not connected — link a Google account for one-click sign-in'}
              </div>
            </div>
            <span className={`badge ${user?.google_linked ? 'badge-success' : 'badge-neutral'}`}>
              {user?.google_linked ? 'Connected' : 'Not connected'}
            </span>
          </div>
        </div>

        {!user?.google_linked && isGoogleClientConfigured && (
          <div className="stack-sm" style={{ alignItems: 'flex-start', maxWidth: 420 }}>
            <label className="field" style={{ width: '100%' }}>
              <span className="field-label">Current password (required to connect Google)</span>
              <input
                type="password"
                className="input"
                autoComplete="current-password"
                placeholder="Enter your current password"
                value={linkPassword}
                onChange={(e) => {
                  setLinkPassword(e.target.value);
                  if (linkError) setLinkError(null);
                  if (linkConflict) setLinkConflict(false);
                }}
              />
            </label>
            <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8, width: '100%' }}>
              <div style={{ flex: '1 1 240px' }}>
                <GoogleSignInButton
                  key={googleBtnKey}
                  text="continue_with"
                  label="Connect Google"
                  onCredential={async (credential) => {
                    setLinkError(null);
                    setLinkConflict(false);
                    setLinkSuccess('');
                    if (!linkPassword.trim()) {
                      setLinkError('Please enter your current password before connecting a Google account.');
                      return;
                    }
                    try {
                      await linkGoogleAccount({ credential, current_password: linkPassword });
                      setLinkPassword('');
                      setLinkSuccess('Google account connected. You can now sign in with Google or your password.');
                      notify('Google account connected');
                    } catch (err) {
                      if (err.code === 'GOOGLE_ALREADY_LINKED') {
                        setLinkConflict(true);
                        setLinkError(null);
                      } else {
                        setLinkError(err.message || 'Could not connect Google account.');
                      }
                    }
                  }}
                  onError={(msg) => setLinkError(msg)}
                />
              </div>
              {(linkPassword || linkError || linkConflict) && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    setLinkPassword('');
                    setLinkError(null);
                    setLinkConflict(false);
                  }}
                >
                  Cancel
                </button>
              )}
            </div>
          </div>
        )}

        {linkConflict && (
          <div className="card-subtle stack-sm" style={{ borderColor: 'var(--warning-border)', background: 'var(--warning-bg)' }} role="alert">
            <div className="inline-actions" style={{ gap: 8 }}>
              <AlertTriangle size={18} color="var(--warning-text)" aria-hidden="true" />
              <strong style={{ color: 'var(--warning-text)' }}>This Google account is already connected</strong>
            </div>
            <p className="text-sm">
              This Google account is associated with another ClaimPilot account. To access that account, sign out and continue with Google. Your current account and its saved data have not been changed.
            </p>
            <div className="inline-actions" style={{ flexWrap: 'wrap', gap: 8 }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => {
                  setLinkConflict(false);
                  setGoogleBtnKey((k) => k + 1);
                }}
              >
                Choose another Google account
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setLinkConflict(false);
                  setLinkPassword('');
                }}
              >
                Continue with my current account
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowSignOutSwitchConfirm(true)}
              >
                Sign out and sign in with Google
              </button>
            </div>
          </div>
        )}

        {user?.google_linked && (
          canUnlinkGoogle ? (
            <div className="stack-sm" style={{ maxWidth: 420 }}>
              <label className="field">
                <span className="field-label">Current password (required to disconnect Google)</span>
                <input
                  type="password"
                  className="input"
                  autoComplete="current-password"
                  placeholder="Enter your current password"
                  value={unlinkPassword}
                  onChange={(e) => {
                    setUnlinkPassword(e.target.value);
                    if (linkError) setLinkError(null);
                  }}
                />
              </label>
              <div className="inline-actions">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={unlinkBusy || !unlinkPassword.trim()}
                  onClick={() => setShowUnlinkConfirm(true)}
                >
                  <Unlink size={14} aria-hidden="true" />
                  <span>{unlinkBusy ? 'Disconnecting...' : 'Disconnect Google'}</span>
                </button>
              </div>
            </div>
          ) : (
            <p className="text-muted text-sm">
              Google Sign-In is your only sign-in method on this account, so it cannot be disconnected.
            </p>
          )
        )}

        {linkSuccess && (
          <div className="text-sm" style={{ color: 'var(--success-text)' }} role="status">
            {linkSuccess}
          </div>
        )}
        {linkError && <div className="alert alert-error text-sm" role="alert">{linkError}</div>}
      </div>

      <div className="card stack-sm">
        <h3 className="card-title">Data Privacy &amp; Account Control</h3>
        <p className="text-muted text-sm">Export all your registered products, claims, document metadata, and reminders as JSON, or permanently delete your account.</p>
        <div className="inline-actions mt-2">
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleExport}>
            <Download size={14} /> Export My Data (JSON)
          </button>
          <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => setShowDelete(true)}>
            <Trash2 size={14} /> Delete Account
          </button>
        </div>
      </div>

      <ConfirmModal
        open={showUnlinkConfirm}
        title="Disconnect Google Sign-In?"
        message="You will still be able to sign in with your email and password, and all your products, claims, and documents will remain intact."
        confirmLabel="Disconnect Google"
        onConfirm={handleConfirmUnlink}
        onCancel={() => setShowUnlinkConfirm(false)}
      />

      <ConfirmModal
        open={showSignOutSwitchConfirm}
        title="Sign out to switch accounts?"
        message="Signing out ends your current session so you can sign in with that Google account. Your current account and saved data remain unchanged."
        confirmLabel="Sign out"
        onConfirm={handleConfirmSignOutToGoogle}
        onCancel={() => setShowSignOutSwitchConfirm(false)}
      />

      <ConfirmModal
        open={showDelete}
        title="Permanently delete your account?"
        message="This permanently removes your profile, products, uploaded Vault documents, claims, and reminders from the database."
        confirmLabel="Delete Permanently"
        onConfirm={handleDeleteAccount}
        onCancel={() => setShowDelete(false)}
      />
    </div>
  );
}
