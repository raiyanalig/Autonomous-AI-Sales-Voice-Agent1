import { useOutletContext } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { API_BASE_URL } from '../services/apiClient';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

export function SystemStatusPage() {
  const { health } = useOutletContext();

  const statusVariant =
    health.status === 'connected'
      ? 'success'
      : health.status === 'checking'
        ? 'warning'
        : 'danger';

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title="FastAPI Backend Diagnostics"
          description="Verifies live REST communication between the React frontend and FastAPI server."
          action={
            <Button
              variant="primary"
              size="sm"
              onClick={health.refresh}
              disabled={health.isChecking}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${health.isChecking ? 'animate-spin' : ''}`}
              />
              Run Health Check
            </Button>
          }
        />
        <CardContent className="space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-medium text-slate-500">Connection State</p>
              <div className="mt-2">
                <StatusBadge
                  variant={statusVariant}
                  label={health.status.toUpperCase()}
                  showDot
                />
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-medium text-slate-500">Configured API Base URL</p>
              <p className="mt-2 break-all font-mono text-xs font-semibold text-slate-900">
                {API_BASE_URL}
              </p>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-medium text-slate-500">Health Endpoint</p>
              <p className="mt-2 font-mono text-xs font-semibold text-slate-900">
                GET /api/v1/health
              </p>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Latest Response Payload
            </p>
            <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 font-mono text-xs text-slate-100">
              {health.data
                ? JSON.stringify(
                    {
                      status: health.data.status,
                      application: health.data.application,
                    },
                    null,
                    2
                  )
                : health.error
                  ? JSON.stringify({ error: health.error }, null, 2)
                  : 'Checking backend health...'}
            </pre>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
