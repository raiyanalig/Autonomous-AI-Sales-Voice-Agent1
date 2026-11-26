import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Target } from 'lucide-react';
import { listLeads } from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

const STATUS_FILTERS = ['', 'HOT', 'WARM', 'COLD', 'CONVERTED', 'LOST'];

const STATUS_VARIANT = {
  HOT: 'danger',
  WARM: 'warning',
  COLD: 'neutral',
  CONVERTED: 'success',
  LOST: 'neutral',
};

export function LeadsPage() {
  const [statusFilter, setStatusFilter] = useState('');
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchLeads = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listLeads(statusFilter || null);
      setLeads(data.leads || []);
    } catch (err) {
      setError(err?.message || 'Unable to load leads.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    fetchLeads();
  }, [fetchLeads]);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title={`CRM Leads (${leads.length})`}
          description="Rule-based + AI-assisted lead qualification synced from sales conversations"
          action={
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
              >
                {STATUS_FILTERS.map((st) => (
                  <option key={st || 'all'} value={st}>
                    {st || 'All Stages'}
                  </option>
                ))}
              </select>
              <Button variant="secondary" size="sm" onClick={fetchLeads} disabled={loading}>
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            </div>
          }
        />
        <CardContent>
          {error ? <p className="mb-3 text-xs text-rose-600">{error}</p> : null}
          {leads.length === 0 ? (
            <div className="flex flex-col items-center py-10 text-center text-xs text-slate-500">
              <Target className="mb-2 h-6 w-6 text-slate-400" />
              No CRM leads matched this filter. Run a voice or chat conversation to qualify leads.
            </div>
          ) : (
            <div className="space-y-3">
              {leads.map((lead) => (
                <div
                  key={lead.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        variant={STATUS_VARIANT[lead.status] || 'neutral'}
                        label={`${lead.status} • Score ${lead.score}`}
                      />
                      <span className="font-medium text-slate-900">
                        {lead.product_interest || 'General CRM Inquiry'}
                      </span>
                    </div>
                    <span className="text-xs text-slate-500">
                      Customer ID: {lead.customer_id.slice(0, 8)}...
                    </span>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-slate-600 sm:grid-cols-4">
                    <span>Budget: {lead.budget ?? 'Unknown'}</span>
                    <span>Team Size: {lead.company_size ?? 'Unknown'}</span>
                    <span>Timeline: {lead.purchase_timeline || 'Unknown'}</span>
                    <span>Current Tool: {lead.current_solution || 'Unknown'}</span>
                  </div>
                  {lead.qualification_reason ? (
                    <p className="mt-2 text-xs text-slate-700">{lead.qualification_reason}</p>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
