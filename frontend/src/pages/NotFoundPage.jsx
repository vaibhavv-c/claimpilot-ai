import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

export function NotFoundPage() {
  return (
    <div className="auth-viewport">
      <div className="auth-card" style={{ textAlign: 'center', alignItems: 'center' }}>
        <div className="font-mono" style={{ fontSize: '3rem', fontWeight: 800, color: 'var(--accent-secondary)', lineHeight: 1 }}>
          404
        </div>
        <h1 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Page not found</h1>
        <p className="text-muted text-sm">That route does not exist in ClaimPilot AI.</p>
        <Link to="/" className="btn btn-primary btn-sm">
          <ArrowLeft size={15} /> Back to Home
        </Link>
      </div>
    </div>
  );
}
