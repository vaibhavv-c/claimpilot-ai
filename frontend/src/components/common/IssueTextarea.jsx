/**
 * Reusable textarea with live, theme-aware character counter and subtle progress bar.
 * Colour states: 0-79% muted, 80-94% subtle warning, 95-99% strong warning, 100% limit reached.
 */
export function IssueTextarea({
  id,
  value = '',
  onChange,
  maxLength = 2000,
  rows = 4,
  placeholder = '',
  required = false,
  disabled = false,
  className = '',
  ariaLabel,
}) {
  const safeVal = String(value ?? '');
  const count = safeVal.length;
  const pct = maxLength > 0 ? Math.min(100, Math.round((count / maxLength) * 100)) : 0;

  let toneColor = 'var(--text-muted)';
  let barColor = 'var(--border-strong)';
  if (pct >= 100) {
    toneColor = 'var(--error-text)';
    barColor = 'var(--error)';
  } else if (pct >= 95) {
    toneColor = 'var(--warning-text)';
    barColor = 'var(--error)';
  } else if (pct >= 80) {
    toneColor = 'var(--warning-text)';
    barColor = 'var(--warning)';
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%' }}>
      <textarea
        id={id}
        className={`textarea ${className}`.trim()}
        value={safeVal}
        onChange={onChange}
        maxLength={maxLength}
        rows={rows}
        placeholder={placeholder}
        required={required}
        disabled={disabled}
        aria-label={ariaLabel}
      />
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
        <div
          aria-hidden="true"
          style={{
            flex: 1,
            height: 3,
            borderRadius: 999,
            background: 'var(--border-subtle)',
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${pct}%`,
              height: '100%',
              background: barColor,
              transition: 'width 140ms ease, background-color 140ms ease',
            }}
          />
        </div>
        <span
          className="text-sm"
          style={{
            color: toneColor,
            fontVariantNumeric: 'tabular-nums',
            fontWeight: pct >= 80 ? 600 : 500,
            fontSize: '0.78rem',
            whiteSpace: 'nowrap',
          }}
          aria-live={pct >= 95 ? 'polite' : 'off'}
        >
          {count.toLocaleString()} / {maxLength.toLocaleString()}
          {pct >= 100 ? ' (limit reached)' : ''}
        </span>
      </div>
    </div>
  );
}
