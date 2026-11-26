import { Card } from './Card';
import { StatusBadge } from './StatusBadge';

/**
 * Reusable KPI metric card for the SalesPilot AI dashboard.
 */
export function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
  badgeLabel = 'Demo Data',
  accentColor = 'indigo',
}) {
  const accentClasses = {
    indigo: 'bg-indigo-50 text-indigo-600 ring-indigo-100',
    emerald: 'bg-emerald-50 text-emerald-600 ring-emerald-100',
    amber: 'bg-amber-50 text-amber-600 ring-amber-100',
    sky: 'bg-sky-50 text-sky-600 ring-sky-100',
  };

  return (
    <Card className="p-5 transition-shadow hover:shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div
          className={`flex h-10 w-10 items-center justify-center rounded-lg ring-1 ${
            accentClasses[accentColor] || accentClasses.indigo
          }`}
        >
          {Icon ? <Icon className="h-5 w-5" aria-hidden="true" /> : null}
        </div>
        {badgeLabel ? <StatusBadge variant="neutral" label={badgeLabel} /> : null}
      </div>

      <div className="mt-4">
        <p className="text-sm font-medium text-slate-500">{title}</p>
        <p className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">
          {value}
        </p>
        {subtitle ? (
          <p className="mt-1.5 text-xs text-slate-500">{subtitle}</p>
        ) : null}
      </div>
    </Card>
  );
}
