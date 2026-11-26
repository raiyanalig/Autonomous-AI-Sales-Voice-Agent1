import { useCallback, useEffect, useState } from 'react';
import { BarChart3, RefreshCw } from 'lucide-react';
import { getDashboardOverview } from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';

function ProgressBar({ label, count, total, colorClass }) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0;
  return (
    <div className="space-y-1 text-xs">
      <div className="flex justify-between font-medium text-slate-700">
        <span>{label}</span>
        <span>
          {count} ({pct}%)
        </span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full ${colorClass}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function AnalyticsPage() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getDashboardOverview();
      setOverview(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const totalLeads = overview?.total_leads || 0;
  const totalSentiments = overview
    ? overview.sentiment_breakdown.positive +
      overview.sentiment_breakdown.neutral +
      overview.sentiment_breakdown.negative +
      overview.sentiment_breakdown.unknown
    : 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-indigo-600" />
          <h2 className="text-base font-semibold text-slate-900">
            Live CRM &amp; Voice Analytics
          </h2>
        </div>
        <Button variant="secondary" size="sm" onClick={load} disabled={loading}>
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {overview ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader
              title="Lead Qualification Funnel"
              description={`Conversion rate: ${overview.conversion_rate}% across ${overview.total_conversations} conversations`}
            />
            <CardContent className="space-y-3">
              <ProgressBar
                label="Hot Leads"
                count={overview.lead_breakdown.hot}
                total={totalLeads}
                colorClass="bg-rose-500"
              />
              <ProgressBar
                label="Warm Leads"
                count={overview.lead_breakdown.warm}
                total={totalLeads}
                colorClass="bg-amber-500"
              />
              <ProgressBar
                label="Cold Leads"
                count={overview.lead_breakdown.cold}
                total={totalLeads}
                colorClass="bg-slate-400"
              />
              <ProgressBar
                label="Converted Leads"
                count={overview.lead_breakdown.converted}
                total={totalLeads}
                colorClass="bg-emerald-500"
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader
              title="Sentiment & Channel Mix"
              description={`${overview.voice_conversations} Voice • ${overview.web_conversations} Web`}
            />
            <CardContent className="space-y-3">
              <ProgressBar
                label="Positive Sentiment"
                count={overview.sentiment_breakdown.positive}
                total={totalSentiments}
                colorClass="bg-emerald-500"
              />
              <ProgressBar
                label="Neutral Sentiment"
                count={overview.sentiment_breakdown.neutral}
                total={totalSentiments}
                colorClass="bg-indigo-400"
              />
              <ProgressBar
                label="Negative Sentiment"
                count={overview.sentiment_breakdown.negative}
                total={totalSentiments}
                colorClass="bg-rose-500"
              />
              <ProgressBar
                label="Voice vs Total Conversations"
                count={overview.voice_conversations}
                total={overview.total_conversations}
                colorClass="bg-indigo-600"
              />
            </CardContent>
          </Card>
        </div>
      ) : (
        <Card>
          <CardContent className="py-8 text-center text-xs text-slate-500">
            Loading live analytics from PostgreSQL...
          </CardContent>
        </Card>
      )}
    </div>
  );
}
