"use client";

import Link from "next/link";
import { useCallback } from "react";

import { CrmEmpty, CrmLoading } from "@/components/crm/resource-states";
import { StageBadge, formatValue } from "@/components/crm/crm-ui";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Button } from "@/components/ui/button";
import { useApiResource } from "@/hooks/use-api-resource";
import { getOverview } from "@/lib/api/crm";

const METRICS = [
  { key: "companies", label: "Companies" },
  { key: "contacts", label: "Contacts" },
  { key: "leads_open", label: "Open leads" },
  { key: "pipeline_value", label: "Open pipeline value" },
] as const;

export function CrmOverviewPanel() {
  const loader = useCallback(
    async (token: string) => (await getOverview(token)).data,
    [],
  );
  const { data, loading, error, reload } = useApiResource(loader);

  if (loading && !data) {
    return <CrmLoading label="Loading CRM metrics…" />;
  }
  if (error && !data) {
    return (
      <ErrorDisplay
        message={error}
        action={
          <Button variant="secondary" size="sm" onClick={() => void reload()}>
            Try again
          </Button>
        }
      />
    );
  }
  if (!data) {
    return null;
  }

  const empty =
    data.companies === 0 && data.contacts === 0 && data.leads_total === 0;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {METRICS.map((metric) => {
          const value = data[metric.key];
          return (
            <Card key={metric.key}>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-ink-subtle">
                  {metric.label}
                </p>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-ink">
                  {metric.key === "pipeline_value"
                    ? formatValue(Number(value))
                    : value}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {empty ? (
        <CrmEmpty
          title="Your CRM is empty"
          description="Create a company, add a contact, and then open your first lead to populate the pipeline."
          action={
            <Link
              href="/leads/new"
              className="inline-flex h-8 items-center rounded-control bg-brand px-3 text-xs font-medium text-white hover:bg-brand-strong"
            >
              Create your first lead
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Pipeline by stage</CardTitle>
                <CardDescription>
                  Active leads only. Values use the lead estimate.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.stages.map((stage) => {
                const max = Math.max(
                  1,
                  ...data.stages.map((item) => item.count),
                );
                return (
                  <div key={stage.stage}>
                    <div className="flex items-center justify-between gap-3">
                      <StageBadge stage={stage.stage} />
                      <span className="text-xs text-ink-subtle">
                        {stage.count} · {formatValue(stage.value)}
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full rounded-full bg-surface-muted">
                      <div
                        className="h-1.5 rounded-full bg-brand"
                        style={{ width: `${(stage.count / max) * 100}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Recent CRM activity</CardTitle>
                <CardDescription>
                  The latest notes, calls and tasks on your leads.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              {data.recent_activities.length === 0 ? (
                <p className="text-sm text-ink-muted">
                  No activities recorded yet. Open a lead to add one.
                </p>
              ) : (
                <ul className="space-y-3">
                  {data.recent_activities.map((activity) => (
                    <li
                      key={activity.id}
                      className="flex items-start justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-ink">
                          {activity.subject}
                        </p>
                        <p className="truncate text-xs text-ink-subtle">
                          {activity.activity_type} ·{" "}
                          <Link
                            href={`/leads/${activity.lead_id}`}
                            className="text-brand hover:underline"
                          >
                            {activity.lead_title}
                          </Link>
                        </p>
                      </div>
                      <span className="shrink-0 text-xs text-ink-subtle">
                        {new Date(activity.created_at).toLocaleDateString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
