import { FlaskConical } from 'lucide-react';
import { AppLayout } from '../components/layout/AppLayout';
import { ClaimWorkflowPage } from './ClaimWorkflowPage';
import { useDocumentMeta } from '../hooks/useDocumentMeta';

export function GuestPage() {
  useDocumentMeta({
    title: 'Guest Demo',
    description: 'Try ClaimPilot AI without creating an account using a temporary isolated session.',
    noindex: true,
  });

  return (
    <AppLayout>
      <div className="stack-md">
        <div className="alert alert-info">
          <FlaskConical size={17} className="alert-icon" aria-hidden="true" />
          <div className="alert-content">
            <strong>Temporary Guest Session:</strong> Upload an invoice or try a synthetic sample.
            Guest data stays in memory (expires automatically) and is isolated from registered accounts.
          </div>
        </div>
        <ClaimWorkflowPage />
      </div>
    </AppLayout>
  );
}
