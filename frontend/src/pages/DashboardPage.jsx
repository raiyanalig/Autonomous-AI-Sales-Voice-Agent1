import { useCallback, useEffect, useState } from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarCheck,
  CheckCircle2,
  Mic,
  PhoneCall,
  RefreshCw,
  Server,
  Smile,
  TrendingUp,
  UserCheck,
  Users,
} from 'lucide-react';
import { API_BASE_URL } from '../services/apiClient';
import { getDashboardOverview } from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { MetricCard } from '../components/ui/MetricCard';
import { StatusBadge } from '../components/ui/StatusBadge';

export function DashboardPage() {
  const { health } = useOutletContext();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDashboardOverview();
      setOverview(data);
    } catch (err) {
      setError(err?.message || 'Unable to load dashboard metrics from PostgreSQL.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const kpis = overview
    ? [
        {
          title: 'Total Conversations',
          value: String(overview.total_conversations),
          subtitle: `${overview.voice_conversations} voice • ${overview.web_conversations} web`,
          icon: PhoneCall,
          badgeLabel: 'Live PostgreSQL',
          accentColor: 'indigo',
        },
        {
          title: 'Total Customers',
          value: String(overview.total_customers),
          subtitle: `${overview.total_leads} tracked CRM leads`,
          icon: Users,
          badgeLabel: 'Live PostgreSQL',
          accentColor: 'sky',
        },
        {
          title: 'Qualified Leads',
          value: String(overview.qualified_leads),
          subtitle: `${overview.lead_breakdown.hot} Hot • ${overview.lead_breakdown.warm} Warm • ${overview.lead_breakdown.cold} Cold`,
          icon: UserCheck,
          badgeLabel: 'Live PostgreSQL',
          accentColor: 'amber',
        },
        {
          title: 'Appointments Booked',
          value: String(overview.appointments_booked),
          subtitle: `Conversion rate: ${overview.conversion_rate}%`,
          icon: CalendarCheck,
          badgeLabel: 'Live PostgreSQL',
          accentColor: 'emerald',
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Top Action Header */}
      <div className="flex flex-col justify-between gap-4 rounded-xl border border-indigo-200/80 bg-indigo-50/70 p-5 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <StatusBadge variant="success" label="Live PostgreSQL Data" />
            <StatusBadge variant="info" label="Module 8 Active" />
          </div>
          <h2 className="mt-2 text-lg font-semibold text-slate-900">
            SalesPilot AI Business Overview
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Real-time conversations, lead qualification, sentiment analysis, appointments, and call
            summaries directly from PostgreSQL.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={loadOverview} disabled={loading}>
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Data
          </Button>
          <Link to="/voice">
            <Button size="sm">
              <Mic className="h-3.5 w-3.5" />
              Launch Voice Agent
            </Button>
          </Link>
        </div>
      </div>

      {error ? (
        <div className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          <div>
            <p className="font-semibold">Failed to load dashboard overview</p>
            <p className="mt-0.5 text-xs">{error}</p>
          </div>
        </div>
      ) : null}

      {/* KPI Metrics Grid */}
      <section aria-label="Live Sales KPI Summary">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {overview
            ? kpis.map((metric) => <MetricCard key={metric.title} {...metric} />)
            : ['Total Conversations', 'Total Customers', 'Qualified Leads', 'Appointments Booked'].map(
                (label) => (
                  <MetricCard
                    key={label}
                    title={label}
                    value={loading ? '...' : '0'}
                    subtitle="Loading live PostgreSQL metrics"
                    badgeLabel="Live DB"
                    icon={TrendingUp}
                  />
                )
              )}
        </div>
      </section>

      {/* Lead Distribution + Sentiment + Backend Connection */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader title="Lead Stage Breakdown" description="Hot, warm, cold & converted leads" />
          <CardContent>
            {overview ? (
              <dl className="space-y-2.5 text-sm">
                <div className="flex items-center justify-between rounded-lg bg-rose-50 px-3 py-2">
                  <dt className="font-medium text-rose-900">Hot Leads</dt>
                  <dd className="font-semibold text-rose-700">{overview.lead_breakdown.hot}</dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-amber-50 px-3 py-2">
                  <dt className="font-medium text-amber-900">Warm Leads</dt>
                  <dd className="font-semibold text-amber-700">{overview.lead_breakdown.warm}</dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-slate-100 px-3 py-2">
                  <dt className="font-medium text-slate-800">Cold Leads</dt>
                  <dd className="font-semibold text-slate-700">{overview.lead_breakdown.cold}</dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-emerald-50 px-3 py-2">
                  <dt className="font-medium text-emerald-900">Converted</dt>
                  <dd className="font-semibold text-emerald-700">{overview.lead_breakdown.converted}</dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-slate-500">No lead data loaded yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Customer Sentiment"
            description="Aggregated from completed call summaries"
          />
          <CardContent>
            {overview ? (
              <dl className="space-y-2.5 text-sm">
                <div className="flex items-center justify-between rounded-lg bg-emerald-50 px-3 py-2">
                  <dt className="flex items-center gap-2 font-medium text-emerald-900">
                    <Smile className="h-4 w-4 text-emerald-600" /> Positive
                  </dt>
                  <dd className="font-semibold text-emerald-700">
                    {overview.sentiment_breakdown.positive}
                  </dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-slate-100 px-3 py-2">
                  <dt className="font-medium text-slate-800">Neutral</dt>
                  <dd className="font-semibold text-slate-700">
                    {overview.sentiment_breakdown.neutral}
                  </dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-rose-50 px-3 py-2">
                  <dt className="font-medium text-rose-900">Negative</dt>
                  <dd className="font-semibold text-rose-700">
                    {overview.sentiment_breakdown.negative}
                  </dd>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-amber-50 px-3 py-2">
                  <dt className="font-medium text-amber-900">Frustration Flagged</dt>
                  <dd className="font-semibold text-amber-700">
                    {overview.sentiment_breakdown.frustrated_count}
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-slate-500">No sentiment summaries yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Backend & API Status"
            description={`${API_BASE_URL || 'same-origin'}/api/v1/health`}
            action={
              <Button variant="secondary" size="sm" onClick={health.refresh} disabled={health.isChecking}>
                <RefreshCw className={`h-3.5 w-3.5 ${health.isChecking ? 'animate-spin' : ''}`} />
                Check
              </Button>
            }
          />
          <CardContent>
            {health.status === 'connected' && health.data ? (
              <div className="space-y-3">
                <div className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50/70 p-3">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <div className="text-xs text-emerald-900">
                    <p className="font-semibold">Connected to {health.data.application}</p>
                    <p className="mt-0.5">Latency: {health.data.latencyMs} ms</p>
                  </div>
                </div>
                <div className="flex justify-between text-xs text-slate-600">
                  <span>Conversion Rate</span>
                  <span className="font-semibold text-slate-900">
                    {overview ? `${overview.conversion_rate}%` : '—'}
                  </span>
                </div>
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                <Server className="h-4 w-4 shrink-0" />
                <span>{health.error || 'Checking backend health...'}</span>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Conversations & Recent Appointments */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Recent Conversations"
            description="Latest voice & web customer interactions"
            action={
              <Link to="/conversations" className="text-xs font-medium text-indigo-600 hover:underline">
                View all
              </Link>
            }
          />
          <CardContent>
            {overview?.recent_conversations?.length ? (
              <div className="divide-y divide-slate-100">
                {overview.recent_conversations.map((conv) => (
                  <div key={conv.id} className="flex items-center justify-between py-2.5 text-sm">
                    <div>
                      <p className="font-medium text-slate-900">{conv.customer_name}</p>
                      <p className="text-xs text-slate-500">
                        {conv.channel} • {conv.language || 'en'} • {conv.message_count} msgs
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {conv.escalated_to_human ? (
                        <StatusBadge variant="warning" label="Escalated" />
                      ) : null}
                      <StatusBadge
                        variant={conv.status === 'COMPLETED' ? 'success' : 'info'}
                        label={conv.status}
                      />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No conversations recorded yet. Start one from AI Voice Agent or AI Sales Chat.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Recent Appointments"
            description="Confirmed & scheduled demos in PostgreSQL"
            action={
              <Link to="/appointments" className="text-xs font-medium text-indigo-600 hover:underline">
                Manage
              </Link>
            }
          />
          <CardContent>
            {overview?.recent_appointments?.length ? (
              <div className="divide-y divide-slate-100">
                {overview.recent_appointments.map((appt) => (
                  <div key={appt.id} className="flex items-center justify-between py-2.5 text-sm">
                    <div>
                      <p className="font-medium text-slate-900">{appt.title}</p>
                      <p className="text-xs text-slate-500">
                        {appt.customer_name} • {new Date(appt.start_time).toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge
                      variant={
                        appt.status === 'CANCELLED'
                          ? 'danger'
                          : appt.status === 'COMPLETED'
                          ? 'success'
                          : 'info'
                      }
                      label={appt.status}
                    />
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No appointments scheduled yet.</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Latest Call Summaries */}
      <Card>
        <CardHeader
          title="Latest Call Summaries"
          description="Structured outcomes, objections, and recommended next actions"
        />
        <CardContent>
          {overview?.latest_call_summaries?.length ? (
            <div className="space-y-3">
              {overview.latest_call_summaries.map((sum) => (
                <div
                  key={sum.id}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {sum.customer_name || 'Customer'}{' '}
                      {sum.company_name ? `• ${sum.company_name}` : ''}
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {sum.lead_score !== null && sum.lead_score !== undefined ? (
                        <StatusBadge variant="info" label={`Score ${sum.lead_score}`} />
                      ) : null}
                      {sum.sentiment ? <StatusBadge variant="neutral" label={sum.sentiment} /> : null}
                      {sum.appointment_status ? (
                        <StatusBadge variant="success" label={`Appt: ${sum.appointment_status}`} />
                      ) : null}
                    </div>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{sum.summary}</p>
                  {sum.recommended_action ? (
                    <p className="mt-1 text-xs text-indigo-700">
                      Next step: {sum.recommended_action}
                    </p>
                  ) : null}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              No call summaries generated yet. End a conversation to generate a structured summary.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
