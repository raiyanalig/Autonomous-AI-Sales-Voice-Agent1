const VARIANT_STYLES = {
  success: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  warning: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  danger: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  info: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  neutral: 'bg-slate-100 text-slate-700 ring-slate-500/20',
};

const DOT_STYLES = {
  success: 'bg-emerald-500',
  warning: 'bg-amber-500',
  danger: 'bg-rose-500',
  info: 'bg-indigo-500',
  neutral: 'bg-slate-400',
};

export function StatusBadge({
  variant = 'neutral',
  label,
  showDot = false,
  pulse = false,
  className = '',
}) {
  const style = VARIANT_STYLES[variant] || VARIANT_STYLES.neutral;
  const dotStyle = DOT_STYLES[variant] || DOT_STYLES.neutral;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${style} ${className}`}
    >
      {showDot ? (
        <span className="relative flex h-2 w-2">
          {pulse ? (
            <span
              className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-75 ${dotStyle}`}
            />
          ) : null}
          <span className={`relative inline-flex h-2 w-2 rounded-full ${dotStyle}`} />
        </span>
      ) : null}
      {label}
    </span>
  );
}
