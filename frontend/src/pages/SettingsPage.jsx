import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Download, Trash2 } from 'lucide-react';
import { ConfirmModal } from '../components/common/ConfirmModal';
import { GoogleSignInButton, isGoogleClientConfigured } from '../components/common/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { api } from '../services/api';

export function SettingsPage() {
  const { user, updateProfile, linkGoogleAccount, logout } = useAuth();
  const [linkPassword, setLinkPassword] = useState('');
  const [linkError, setLinkError] = useState(null);
  const [linkSuccess, setLinkSuccess] = useState(false);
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

      <div className="card stack-sm">
        <h3 className="card-title">Connected Sign-In Methods</h3>
        <div className="inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div className="text-sm">
            <strong>Email &amp; Password</strong> — <span className="text-muted">{user?.auth_provider === 'google' ? 'Not set (Google-only account)' : 'Enabled'}</span>
          </div>
          <span className={`badge ${user?.auth_provider === 'google' ? 'badge-neutral' : 'badge-success'}`}>
            {user?.auth_provider === 'google' ? 'Google-only' : 'Active'}
          </span>
        </div>
        <div className="inline-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div className="text-sm">
            <strong>Google Sign-In</strong> — <span className="text-muted">{user?.google_linked ? 'Linked to this account' : 'Not linked'}</span>
          </div>
          <span className={`badge ${user?.google_linked ? 'badge-success' : 'badge-neutral'}`}>
            {user?.google_linked ? 'Linked' : 'Not linked'}
          </span>
        </div>
        {!user?.google_linked && isGoogleClientConfigured && (
          <div className="mt-2 stack-sm" style={{ alignItems: 'flex-start', maxWidth: 380 }}>
            <label className="field" style={{ width: '100%' }}>
              <span className="field-label">Current password (required to link Google)</span>
              <input
                type="password"
                className="input"
                autoComplete="current-password"
                placeholder="Enter your current password"
                value={linkPassword}
                onChange={(e) => {
                  setLinkPassword(e.target.value);
                  if (linkError) setLinkError(null);
                }}
              />
            </label>
            <GoogleSignInButton
              text="continue_with"
              label="Link Google Account"
              onCredential={async (credential) => {
                setLinkError(null);
                setLinkSuccess(false);
                if (!linkPassword.trim()) {
                  setLinkError('Please enter your current password before linking a Google account.');
                  return;
                }
                try {
                  await linkGoogleAccount({ credential, current_password: linkPassword });
                  setLinkPassword('');
                  setLinkSuccess(true);
                  notify('Google account linked successfully');
                } catch (err) {
                  setLinkError(err.message || 'Could not link Google account.');
                }
              }}
              onError={(msg) => setLinkError(msg)}
            />
          </div>
        )}
        {linkSuccess && <div className="text-sm" style={{ color: 'var(--success-text)' }}>Google account linked. You can now sign in with Google or your password.</div>}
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
