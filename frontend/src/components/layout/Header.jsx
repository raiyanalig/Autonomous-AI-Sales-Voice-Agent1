import { Menu, RefreshCw } from 'lucide-react';
import { Button } from '../ui/Button';
import { StatusBadge } from '../ui/StatusBadge';

function getStatusBadgeProps(status) {
  switch (status) {
    case 'connected':
      return {
        variant: 'success',
        label: 'API Connected',
        showDot: true,
        pulse: true,
      };
    case 'checking':
      return {
        variant: 'warning',
        label: 'Checking API...',
        showDot: true,
        pulse: false,
      };
    default:
      return {
        variant: 'danger',
        label: 'API Disconnected',
        showDot: true,
        pulse: false,
      };
  }
}

export function Header({ title, onOpenMenu, health }) {
  const badgeProps = getStatusBadgeProps(health.status);

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMenu}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-base font-semibold text-slate-900 sm:text-lg">{title}</h1>
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        <StatusBadge {...badgeProps} />
        <Button
          variant="ghost"
          size="sm"
          onClick={health.refresh}
          disabled={health.isChecking}
          title="Re-check FastAPI health endpoint"
          aria-label="Refresh backend connection status"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${health.isChecking ? 'animate-spin' : ''}`}
          />
          <span className="hidden sm:inline">Check</span>
        </Button>
      </div>
    </header>
  );
}
