/**
 * Reusable text input / textarea with live, theme-aware character counter (`0 / MAX`)
 * and subtle progress bar for multiline fields.
 * Colour states: 0-79% muted, 80-94% subtle warning, 95-99% strong warning, 100% limit reached.
 */
export function IssueTextarea({
  id,
  as = 'textarea',
  type = 'text',
  value = '',
  onChange,
  maxLength = 2000,
  rows = 4,
  placeholder = '',
  required = false,
  disabled = false,
  readOnly = false,
  className = '',
  ariaLabel,
  error = null,
  hint = null,
  showBar = undefined,
}) {
  const safeVal = String(value ?? '');
  const count = safeVal.length;
  const pct = maxLength > 0 ? Math.min(100, Math.round((count / maxLength) * 100)) : 0;
  const renderBar = showBar !== undefined ? showBar : as !== 'input';
  const counterId = id ? `${id}-counter` : undefined;
  const errorId = id && error ? `${id}-error` : undefined;
  const describedBy = [counterId, errorId].filter(Boolean).join(' ') || undefined;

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

  const handleChange = (e) => {
    if (!onChange) return;
    const raw = e.target.value;
    if (maxLength > 0 && raw.length > maxLength) {
      const clamped = raw.slice(0, maxLength);
      onChange({ ...e, target: { ...e.target, value: clamped } });
      return;
    }
    onChange(e);
  };

  const invalidStyle = error ? { borderColor: 'var(--error)', boxShadow: '0 0 0 1px var(--error)' } : undefined;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 5, width: '100%' }}>
      {as === 'input' ? (
        <input
          id={id}
          type={type}
          className={`input ${className}`.trim()}
          value={safeVal}
          onChange={handleChange}
          maxLength={maxLength}
          placeholder={placeholder}
          required={required}
          disabled={disabled}
          readOnly={readOnly}
          aria-label={ariaLabel}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          style={invalidStyle}
        />
      ) : (
        <textarea
          id={id}
          className={`textarea ${className}`.trim()}
          value={safeVal}
          onChange={handleChange}
          maxLength={maxLength}
          rows={rows}
          placeholder={placeholder}
          required={required}
          disabled={disabled}
          readOnly={readOnly}
          aria-label={ariaLabel}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          style={invalidStyle}
        />
      )}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
        {renderBar ? (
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
        ) : (
          <span className="text-muted" style={{ fontSize: '0.76rem', flex: 1 }}>
            {hint || ''}
          </span>
        )}
        <span
          id={counterId}
          className="text-sm"
          style={{
            color: toneColor,
            fontVariantNumeric: 'tabular-nums',
            fontWeight: pct >= 80 ? 600 : 500,
            fontSize: '0.76rem',
            whiteSpace: 'nowrap',
          }}
          aria-live={pct >= 95 ? 'polite' : 'off'}
        >
          {count} / {maxLength}
          {pct >= 100 ? ' (limit reached)' : ''}
        </span>
      </div>
      {error && (
        <span id={errorId} role="alert" style={{ color: 'var(--error-text)', fontSize: '0.8rem', fontWeight: 500 }}>
          {error}
        </span>
      )}
    </div>
  );
}
