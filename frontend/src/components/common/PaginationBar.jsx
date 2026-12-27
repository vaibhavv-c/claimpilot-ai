import { ChevronLeft, ChevronRight } from 'lucide-react';

export function PaginationBar({ page, pageSize, totalItems, totalPages, label = 'items', onPageChange }) {
  if (!totalItems || totalItems <= 0) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(totalItems, page * pageSize);

  return (
    <nav
      aria-label={`${label} pagination`}
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12,
        paddingTop: 12,
        borderTop: '1px solid var(--border-subtle)',
        fontSize: '0.85rem',
        color: 'var(--text-secondary)',
      }}
    >
      <span style={{ fontVariantNumeric: 'tabular-nums' }}>
        Showing <strong>{start}–{end}</strong> of <strong>{totalItems}</strong> {label}
      </span>

      <div className="inline-actions" style={{ gap: 8 }}>
        <span className="text-muted" style={{ fontVariantNumeric: 'tabular-nums' }}>
          Page <strong>{page}</strong> of <strong>{Math.max(1, totalPages)}</strong>
        </span>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Previous page"
        >
          <ChevronLeft size={14} aria-hidden="true" />
          <span>Previous</span>
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Next page"
        >
          <span>Next</span>
          <ChevronRight size={14} aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
