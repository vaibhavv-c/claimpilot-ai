import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Calendar, Check } from 'lucide-react';
import { api } from '../services/api';

const BUCKET_LABELS = [
  { key: 'expiring_7d', label: 'Expiring within 7 days', cls: 'badge-error' },
  { key: 'expiring_30d', label: 'Expiring within 30 days', cls: 'badge-warning' },
  { key: 'expiring_90d', label: 'Expiring within 90 days', cls: 'badge-info' },
  { key: 'expired', label: 'Already expired', cls: 'badge-neutral' },
  { key: 'unknown', label: 'Warranty details unknown', cls: 'badge-neutral' },
];

export function RemindersPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    api.listReminders().then(setData).finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleStatus = async (id, status) => {
    await api.updateReminder(id, status);
    load();
  };

  if (loading || !data) return <div className="card loading-card"><div className="spinner" /></div>;

  return (
    <div className="stack-lg fade-in">
      <div>
        <h2 style={{ fontSize: 22, fontWeight: 800 }}>Notifications &amp; Warranty Reminders</h2>
        <p className="text-muted text-sm">Calculated dynamically from your registered products. Export .ics calendar reminders anytime.</p>
      </div>

      <div className="workspace-grid">
        {BUCKET_LABELS.map((b) => {
          const list = data.buckets?.[b.key] || [];
          return (
            <section key={b.key} className="card stack-sm">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3 className="card-title">{b.label}</h3>
                <span className={`badge ${b.cls}`}>{list.length}</span>
              </div>
              {list.length === 0 ? (
                <p className="text-muted text-sm">No products in this bucket.</p>
              ) : (
                list.map((p) => (
                  <Link key={p.id} to={`/products/${p.id}`} className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between', textDecoration: 'none' }}>
                    <span>{p.product_name}</span>
                    <span className="text-muted text-sm">{p.warranty_expiry_date || 'Unknown'}</span>
                  </Link>
                ))
              )}
            </section>
          );
        })}
      </div>

      <section className="card stack-sm">
        <div className="inline-actions"><Bell size={18} /><h3 className="card-title">Saved In-App Reminders ({data.reminders.length})</h3></div>
        {data.reminders.length === 0 ? (
          <p className="text-muted text-sm">Reminders are automatically created when you register a product with a warranty expiry date.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Reminder</th><th>Date</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {data.reminders.map((r) => (
                  <tr key={r.id}>
                    <td><strong>{r.title}</strong></td>
                    <td>{r.reminder_date}</td>
                    <td><span className="badge badge-neutral">{r.status}</span></td>
                    <td>
                      <div className="inline-actions">
                        <a href={api.getReminderIcsUrl(r.id)} className="btn btn-secondary btn-sm" download><Calendar size={13} /> .ics</a>
                        {r.status === 'active' && (
                          <button type="button" className="btn btn-primary btn-sm" onClick={() => handleStatus(r.id, 'completed')}><Check size={13} /> Done</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
