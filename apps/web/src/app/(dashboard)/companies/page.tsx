"use client";

import { useCallback, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { CrmEmpty, CrmLoading } from "@/components/crm/resource-states";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import { createCompany, deleteCompany, listCompanies } from "@/lib/api/crm";
import { authErrorMessage } from "@/lib/auth/messages";

export default function CompaniesPage() {
  const { getAccessToken, hasPermission } = useAuth();
  const canDelete = hasPermission("sales:delete");

  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [website, setWebsite] = useState("");
  const [industry, setIndustry] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const loader = useCallback(
    async (token: string) =>
      (await listCompanies(token, { q: query || undefined, limit: 50 })).data,
    [query],
  );
  const { data, loading, error: loadError, reload } = useApiResource(loader);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getAccessToken();
    if (!token) {
      return;
    }
    if (!name.trim()) {
      setError("Enter a company name.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await createCompany(token, {
        name: name.trim(),
        website: website.trim() || null,
        industry: industry.trim() || null,
      });
      setName("");
      setWebsite("");
      setIndustry("");
      await reload();
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  async function remove(companyId: string, companyName: string) {
    if (!window.confirm(`Delete ${companyName}?`)) {
      return;
    }
    const token = getAccessToken();
    if (!token) {
      return;
    }
    try {
      await deleteCompany(token, companyId);
      await reload();
    } catch (caught) {
      setError(authErrorMessage(caught));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Companies"
        description="Accounts your team is pursuing. Contacts and leads can be linked to a company."
      />

      <Card>
        <CardHeader>
          <CardTitle>Add a company</CardTitle>
        </CardHeader>
        <CardContent>
          {error ? <ErrorDisplay message={error} className="mb-4" /> : null}
          <form onSubmit={create} className="grid gap-3 sm:grid-cols-4" noValidate>
            <Input
              label="Name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              disabled={saving}
            />
            <Input
              label="Website"
              value={website}
              onChange={(event) => setWebsite(event.target.value)}
              placeholder="https://…"
              disabled={saving}
            />
            <Input
              label="Industry"
              value={industry}
              onChange={(event) => setIndustry(event.target.value)}
              disabled={saving}
            />
            <div className="flex items-end">
              <Button type="submit" disabled={saving} className="w-full">
                {saving ? "Saving…" : "Add company"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          setQuery(searchInput.trim());
        }}
        className="flex gap-2"
      >
        <input
          type="search"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Search companies"
          aria-label="Search companies"
          className="h-9 w-full max-w-md rounded-control border border-line-strong bg-surface px-3 text-sm text-ink"
        />
        <Button type="submit" variant="secondary" size="sm">
          Search
        </Button>
      </form>

      {loadError ? <ErrorDisplay message={loadError} /> : null}
      {loading && !data ? <CrmLoading label="Loading companies…" /> : null}

      {data && data.items.length === 0 ? (
        <CrmEmpty
          title="No companies yet"
          description="Add your first account above, then create contacts and leads for it."
        />
      ) : null}

      {data && data.items.length > 0 ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-sm">
              <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-ink-subtle">
                <tr>
                  <th className="px-4 py-3 font-medium">Company</th>
                  <th className="px-4 py-3 font-medium">Industry</th>
                  <th className="px-4 py-3 font-medium">Website</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((company) => (
                  <tr key={company.id}>
                    <td className="px-4 py-3 font-medium text-ink">{company.name}</td>
                    <td className="px-4 py-3 text-ink-muted">
                      {company.industry ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-ink-muted">
                      {company.website ? (
                        <a
                          href={company.website}
                          target="_blank"
                          rel="noreferrer"
                          className="text-brand hover:underline"
                        >
                          {company.website}
                        </a>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {canDelete ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void remove(company.id, company.name)}
                        >
                          Delete
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-line px-4 py-3 text-xs text-ink-subtle">
            {data.total} compan{data.total === 1 ? "y" : "ies"}
          </div>
        </Card>
      ) : null}
    </div>
  );
}
