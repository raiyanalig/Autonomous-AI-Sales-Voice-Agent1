"use client";

import { useCallback, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { SelectField } from "@/components/crm/form-fields";
import { CrmEmpty, CrmLoading } from "@/components/crm/resource-states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import {
  createContact,
  deleteContact,
  listCompanies,
  listContacts,
  type PreferredLanguage,
} from "@/lib/api/crm";
import { authErrorMessage } from "@/lib/auth/messages";

export default function ContactsPage() {
  const { getAccessToken, hasPermission } = useAuth();
  const canDelete = hasPermission("sales:delete");

  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [language, setLanguage] = useState<PreferredLanguage>("english");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const contactsLoader = useCallback(
    async (token: string) =>
      (await listContacts(token, { q: query || undefined, limit: 50 })).data,
    [query],
  );
  const companiesLoader = useCallback(
    async (token: string) =>
      (await listCompanies(token, { limit: 100 })).data.items,
    [],
  );

  const contacts = useApiResource(contactsLoader);
  const companies = useApiResource(companiesLoader);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getAccessToken();
    if (!token) {
      return;
    }
    if (!fullName.trim()) {
      setError("Enter the contact's name.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await createContact(token, {
        full_name: fullName.trim(),
        email: email.trim() || null,
        phone: phone.trim() || null,
        job_title: jobTitle.trim() || null,
        company_id: companyId || null,
        preferred_language: language,
      });
      setFullName("");
      setEmail("");
      setPhone("");
      setJobTitle("");
      setCompanyId("");
      setLanguage("english");
      await contacts.reload();
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  async function remove(contactId: string, name: string) {
    if (!window.confirm(`Delete ${name}?`)) {
      return;
    }
    const token = getAccessToken();
    if (!token) {
      return;
    }
    try {
      await deleteContact(token, contactId);
      await contacts.reload();
    } catch (caught) {
      setError(authErrorMessage(caught));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Contacts"
        description="People you talk to. Each contact records the preferred language for AI conversations."
      />

      <Card>
        <CardHeader>
          <CardTitle>Add a contact</CardTitle>
        </CardHeader>
        <CardContent>
          {error ? <ErrorDisplay message={error} className="mb-4" /> : null}
          <form onSubmit={create} className="grid gap-3 sm:grid-cols-2" noValidate>
            <Input
              label="Full name"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              required
              disabled={saving}
            />
            <Input
              label="Email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={saving}
            />
            <Input
              label="Phone"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              disabled={saving}
            />
            <Input
              label="Job title"
              value={jobTitle}
              onChange={(event) => setJobTitle(event.target.value)}
              disabled={saving}
            />
            <SelectField label="Company (optional)" value={companyId} onChange={setCompanyId}>
              <option value="">No company</option>
              {(companies.data ?? []).map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                </option>
              ))}
            </SelectField>
            <SelectField
              label="Preferred language"
              value={language}
              onChange={(next) => setLanguage(next as PreferredLanguage)}
            >
              <option value="english">English</option>
              <option value="hindi">Hindi</option>
            </SelectField>
            <div className="sm:col-span-2">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Add contact"}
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
          placeholder="Search contacts"
          aria-label="Search contacts"
          className="h-9 w-full max-w-md rounded-control border border-line-strong bg-surface px-3 text-sm text-ink"
        />
        <Button type="submit" variant="secondary" size="sm">
          Search
        </Button>
      </form>

      {contacts.error ? <ErrorDisplay message={contacts.error} /> : null}
      {contacts.loading && !contacts.data ? (
        <CrmLoading label="Loading contacts…" />
      ) : null}

      {contacts.data && contacts.data.items.length === 0 ? (
        <CrmEmpty
          title="No contacts yet"
          description="Add a contact above. Leads require a contact, so this is usually the second step after creating a company."
        />
      ) : null}

      {contacts.data && contacts.data.items.length > 0 ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-sm">
              <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-ink-subtle">
                <tr>
                  <th className="px-4 py-3 font-medium">Contact</th>
                  <th className="px-4 py-3 font-medium">Company</th>
                  <th className="px-4 py-3 font-medium">Email / phone</th>
                  <th className="px-4 py-3 font-medium">Language</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {contacts.data.items.map((contact) => (
                  <tr key={contact.id}>
                    <td className="px-4 py-3">
                      <p className="font-medium text-ink">{contact.full_name}</p>
                      <p className="text-xs text-ink-subtle">
                        {contact.job_title ?? "—"}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">
                      {contact.company_name ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-ink-muted">
                      <p>{contact.email ?? "—"}</p>
                      <p className="text-xs text-ink-subtle">
                        {contact.phone ?? "—"}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={contact.preferred_language === "hindi" ? "brand" : "neutral"}>
                        {contact.preferred_language}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {canDelete ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void remove(contact.id, contact.full_name)}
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
            {contacts.data.total} contact{contacts.data.total === 1 ? "" : "s"}
          </div>
        </Card>
      ) : null}
    </div>
  );
}
