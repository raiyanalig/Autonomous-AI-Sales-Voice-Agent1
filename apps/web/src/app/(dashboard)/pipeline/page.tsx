"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import {
  LEAD_STAGES,
  PriorityBadge,
  formatValue,
  stageLabel,
} from "@/components/crm/crm-ui";
import { CrmLoading } from "@/components/crm/resource-states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorDisplay } from "@/components/ui/error-display";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import { listLeads, setLeadStage, type LeadStage } from "@/lib/api/crm";
import { authErrorMessage } from "@/lib/auth/messages";

export default function PipelinePage() {
  const { getAccessToken } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loader = useCallback(
    async (token: string) =>
      (await listLeads(token, { limit: 100 })).data,
    [],
  );
  const { data, loading, error: loadError, reload } = useApiResource(loader);
  const leads = data?.items ?? [];

  async function moveLead(leadId: string, stage: LeadStage) {
    const token = getAccessToken();
    if (!token) {
      return;
    }
    setBusyId(leadId);
    setError(null);
    try {
      await setLeadStage(token, leadId, stage);
      await reload();
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Pipeline"
        description="A simple board of the default sales pipeline. Move a lead with its stage selector; drag-and-drop comes later."
        actions={<Badge tone="brand">7 stages</Badge>}
      />

      {loadError ? <ErrorDisplay message={loadError} /> : null}
      {error ? <ErrorDisplay message={error} /> : null}
      {loading && !data ? <CrmLoading label="Loading pipeline…" /> : null}

      {data ? (
        <div className="flex gap-4 overflow-x-auto pb-3">
          {LEAD_STAGES.map((stage) => {
            const stageLeads = leads.filter((lead) => lead.stage === stage);
            const value = stageLeads.reduce(
              (sum, lead) => sum + (lead.estimated_value ?? 0),
              0,
            );
            return (
              <section
                key={stage}
                aria-label={stageLabel(stage)}
                className="flex w-72 shrink-0 flex-col rounded-card border border-line bg-surface"
              >
                <header className="flex items-center justify-between border-b border-line px-3 py-2.5">
                  <h2 className="text-sm font-semibold text-ink">
                    {stageLabel(stage)}
                  </h2>
                  <span className="text-xs text-ink-subtle">
                    {stageLeads.length} · {formatValue(value)}
                  </span>
                </header>
                <div className="flex flex-1 flex-col gap-2 p-2">
                  {stageLeads.length === 0 ? (
                    <p className="px-2 py-6 text-center text-xs text-ink-subtle">
                      No leads
                    </p>
                  ) : null}
                  {stageLeads.map((lead) => (
                    <article
                      key={lead.id}
                      className="rounded-control border border-line bg-canvas p-3"
                    >
                      <Link
                        href={`/leads/${lead.id}`}
                        className="text-sm font-medium text-ink hover:text-brand"
                      >
                        {lead.title}
                      </Link>
                      <p className="mt-1 truncate text-xs text-ink-subtle">
                        {lead.company_name ?? lead.contact_name}
                      </p>
                      <div className="mt-2 flex items-center justify-between gap-2">
                        <PriorityBadge priority={lead.priority} />
                        <span className="text-xs font-medium text-ink-muted">
                          {formatValue(lead.estimated_value)}
                        </span>
                      </div>
                      <label className="sr-only" htmlFor={`stage-${lead.id}`}>
                        Move {lead.title}
                      </label>
                      <select
                        id={`stage-${lead.id}`}
                        value={lead.stage}
                        disabled={busyId === lead.id}
                        onChange={(event) =>
                          void moveLead(lead.id, event.target.value as LeadStage)
                        }
                        className="mt-2 h-8 w-full rounded-control border border-line-strong bg-surface px-2 text-xs text-ink"
                      >
                        {LEAD_STAGES.map((option) => (
                          <option key={option} value={option}>
                            {stageLabel(option)}
                          </option>
                        ))}
                      </select>
                    </article>
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      ) : null}

      {data && leads.length === 0 ? (
        <div className="flex items-center gap-3 text-sm text-ink-muted">
          <span>No active leads yet.</span>
          <Link href="/leads/new" className="text-brand hover:underline">
            Create a lead
          </Link>
        </div>
      ) : null}

      <div className="flex gap-2">
        <Button variant="secondary" size="sm" onClick={() => void reload()}>
          Refresh
        </Button>
        <Link
          href="/leads/new"
          className="inline-flex h-8 items-center rounded-control bg-brand px-3 text-xs font-medium text-white hover:bg-brand-strong"
        >
          New lead
        </Link>
      </div>
    </div>
  );
}
