"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { CrmEmpty, CrmLoading } from "@/components/crm/resource-states";
import {
  PriorityBadge,
  StageBadge,
  formatDate,
  formatValue,
} from "@/components/crm/crm-ui";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import { listLeads, type LeadStage } from "@/lib/api/crm";

const PAGE_SIZE = 10;

const STAGE_OPTIONS: { value: LeadStage | ""; label: string }[] = [
  { value: "", label: "All stages" },
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "qualified", label: "Qualified" },
  { value: "demo_scheduled", label: "Demo Scheduled" },
  { value: "proposal", label: "Proposal" },
  { value: "won", label: "Won" },
  { value: "lost", label: "Lost" },
];

export default function LeadsPage() {
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [stage, setStage] = useState<LeadStage | "">("");
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(0);

  const loader = useCallback(
    async (token: string) =>
      (
        await listLeads(token, {
          q: query || undefined,
          stage: stage || undefined,
          include_archived: archived,
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
        })
      ).data,
    [query, stage, archived, page],
  );

  const { data, loading, error, reload } = useApiResource(loader);
  const total = data?.total ?? 0;
  const hasNext = (page + 1) * PAGE_SIZE < total;

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(0);
    setQuery(searchInput.trim());
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leads"
        description="Every sales opportunity in your organization. Representatives only see leads assigned to them."
        actions={
          <Link
            href="/leads/new"
            className="inline-flex h-9 items-center rounded-control bg-brand px-4 text-sm font-medium text-white hover:bg-brand-strong"
          >
            New lead
          </Link>
        }
      />

      <Card>
        <CardContent className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center">
          <form onSubmit={submitSearch} className="flex flex-1 gap-2">
            <input
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search by lead, contact or company"
              aria-label="Search leads"
              className="h-9 w-full rounded-control border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-ink-subtle focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            />
            <Button type="submit" variant="secondary" size="sm">
              Search
            </Button>
          </form>

          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-ink-muted">
              <input
                type="checkbox"
                checked={archived}
                onChange={(event) => {
                  setArchived(event.target.checked);
                  setPage(0);
                }}
                className="size-4 rounded border-line-strong"
              />
              Archived
            </label>
            <label className="sr-only" htmlFor="lead-stage-filter">
              Stage
            </label>
            <select
              id="lead-stage-filter"
              value={stage}
              onChange={(event) => {
                setStage(event.target.value as LeadStage | "");
                setPage(0);
              }}
              className="h-9 rounded-control border border-line-strong bg-surface px-2 text-sm text-ink"
            >
              {STAGE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </CardContent>
      </Card>

      {error ? (
        <ErrorDisplay
          message={error}
          action={
            <Button variant="secondary" size="sm" onClick={() => void reload()}>
              Try again
            </Button>
          }
        />
      ) : null}

      {loading && !data ? <CrmLoading label="Loading leads…" /> : null}

      {data && data.items.length === 0 ? (
        <CrmEmpty
          title="No leads found"
          description="Adjust the filters, or create your first lead to start tracking opportunities."
          action={
            <Link
              href="/leads/new"
              className="inline-flex h-8 items-center rounded-control bg-brand px-3 text-xs font-medium text-white hover:bg-brand-strong"
            >
              Create a lead
            </Link>
          }
        />
      ) : null}

      {data && data.items.length > 0 ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-sm">
              <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-ink-subtle">
                <tr>
                  <th className="px-4 py-3 font-medium">Lead</th>
                  <th className="px-4 py-3 font-medium">Contact</th>
                  <th className="px-4 py-3 font-medium">Stage</th>
                  <th className="px-4 py-3 font-medium">Priority</th>
                  <th className="hidden px-4 py-3 font-medium lg:table-cell">
                    Owner
                  </th>
                  <th className="px-4 py-3 text-right font-medium">Value</th>
                  <th className="hidden px-4 py-3 font-medium md:table-cell">
                    Created
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((lead) => (
                  <tr key={lead.id} className="hover:bg-surface-muted/60">
                    <td className="px-4 py-3">
                      <Link
                        href={`/leads/${lead.id}`}
                        className="font-medium text-ink hover:text-brand"
                      >
                        {lead.title}
                      </Link>
                      <p className="mt-0.5 text-xs text-ink-subtle">
                        {lead.company_name ?? "No company"}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">{lead.contact_name}</td>
                    <td className="px-4 py-3">
                      <StageBadge stage={lead.stage} />
                    </td>
                    <td className="px-4 py-3">
                      <PriorityBadge priority={lead.priority} />
                    </td>
                    <td className="hidden px-4 py-3 text-ink-muted lg:table-cell">
                      {lead.assignee_name ?? "Unassigned"}
                    </td>
                    <td className="px-4 py-3 text-right text-ink">
                      {formatValue(lead.estimated_value)}
                    </td>
                    <td className="hidden px-4 py-3 text-xs text-ink-subtle md:table-cell">
                      {formatDate(lead.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-line px-4 py-3">
            <p className="text-xs text-ink-subtle">
              {total} lead{total === 1 ? "" : "s"} · page {page + 1}
            </p>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={page === 0 || loading}
                onClick={() => setPage((current) => Math.max(0, current - 1))}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={!hasNext || loading}
                onClick={() => setPage((current) => current + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </Card>
      ) : null}
    </div>
  );
}
