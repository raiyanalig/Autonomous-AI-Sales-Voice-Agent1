"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { SelectField, TextareaField } from "@/components/crm/form-fields";
import { CrmLoading } from "@/components/crm/resource-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import { authErrorMessage } from "@/lib/auth/messages";
import {
  createActivity,
  createLead,
  listCompanies,
  listContacts,
  listMembers,
  type LeadPriority,
  type LeadSource,
  type LeadStage,
} from "@/lib/api/crm";

export default function NewLeadPage() {
  const { getAccessToken, hasPermission } = useAuth();
  const router = useRouter();
  const canAssign = hasPermission("sales:assign");

  const companiesLoader = useCallback(
    async (token: string) =>
      (await listCompanies(token, { limit: 100 })).data.items,
    [],
  );
  const contactsLoader = useCallback(
    async (token: string) =>
      (await listContacts(token, { limit: 100 })).data.items,
    [],
  );
  const membersLoader = useCallback(
    async (token: string) => (await listMembers(token)).data,
    [],
  );

  const companies = useApiResource(companiesLoader);
  const contacts = useApiResource(contactsLoader);
  const members = useApiResource(membersLoader);

  const [title, setTitle] = useState("");
  const [contactId, setContactId] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [source, setSource] = useState<LeadSource>("website");
  const [priority, setPriority] = useState<LeadPriority>("medium");
  const [stage, setStage] = useState<LeadStage>("new");
  const [value, setValue] = useState("");
  const [assignee, setAssignee] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!title.trim()) {
      setError("Enter a lead title.");
      return;
    }
    if (!contactId) {
      setError("Select a contact. Create one first if the list is empty.");
      return;
    }
    const token = getAccessToken();
    if (!token) {
      setError("Your session has expired. Please sign in again.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await createLead(token, {
        title: title.trim(),
        contact_id: contactId,
        company_id: companyId || null,
        source,
        priority,
        stage,
        assigned_membership_id: canAssign && assignee ? assignee : null,
        estimated_value: value ? Number(value) : null,
      });
      if (notes.trim()) {
        await createActivity(token, response.data.id, {
          activity_type: "note",
          subject: "Initial note",
          description: notes.trim(),
        });
      }
      router.push(`/leads/${response.data.id}`);
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  }

  if (contacts.loading && !contacts.data) {
    return <CrmLoading label="Loading contacts…" />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="New lead"
        description="A lead links a contact (and optionally a company) to a sales opportunity in the pipeline."
      />

      <Card>
        <CardHeader>
          <CardTitle>Lead details</CardTitle>
        </CardHeader>
        <CardContent>
          {contacts.error ? <ErrorDisplay message={contacts.error} /> : null}

          {contacts.data && contacts.data.length === 0 ? (
            <div className="mb-4 rounded-control border border-warning-soft bg-warning-soft px-3 py-2 text-sm text-warning">
              No contacts exist yet.{" "}
              <Link href="/contacts" className="underline">
                Create a contact
              </Link>{" "}
              first, then return here.
            </div>
          ) : null}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            {error ? <ErrorDisplay message={error} /> : null}

            <Input
              label="Lead title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="e.g. Acme analytics demo"
              required
              disabled={submitting}
            />

            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                label="Contact"
                value={contactId}
                onChange={setContactId}
                required
              >
                <option value="">Select a contact</option>
                {(contacts.data ?? []).map((contact) => (
                  <option key={contact.id} value={contact.id}>
                    {contact.full_name}
                    {contact.company_name ? ` — ${contact.company_name}` : ""}
                  </option>
                ))}
              </SelectField>

              <SelectField label="Company (optional)" value={companyId} onChange={setCompanyId}>
                <option value="">No company</option>
                {(companies.data ?? []).map((company) => (
                  <option key={company.id} value={company.id}>
                    {company.name}
                  </option>
                ))}
              </SelectField>

              <SelectField
                label="Source"
                value={source}
                onChange={(value) => setSource(value as LeadSource)}
              >
                <option value="website">Website</option>
                <option value="referral">Referral</option>
                <option value="outbound">Outbound</option>
                <option value="event">Event</option>
                <option value="other">Other</option>
              </SelectField>

              <SelectField
                label="Priority"
                value={priority}
                onChange={(value) => setPriority(value as LeadPriority)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </SelectField>

              <SelectField
                label="Stage"
                value={stage}
                onChange={(value) => setStage(value as LeadStage)}
              >
                <option value="new">New</option>
                <option value="contacted">Contacted</option>
                <option value="qualified">Qualified</option>
                <option value="demo_scheduled">Demo Scheduled</option>
                <option value="proposal">Proposal</option>
                <option value="won">Won</option>
                <option value="lost">Lost</option>
              </SelectField>

              <Input
                label="Estimated value"
                type="number"
                min="0"
                step="100"
                value={value}
                onChange={(event) => setValue(event.target.value)}
                placeholder="e.g. 12000"
                disabled={submitting}
              />

              {canAssign ? (
                <SelectField
                  label="Assign to"
                  value={assignee}
                  onChange={setAssignee}
                >
                  <option value="">Unassigned</option>
                  {(members.data ?? []).map((member) => (
                    <option key={member.membership_id} value={member.membership_id}>
                      {member.full_name} ({member.role})
                    </option>
                  ))}
                </SelectField>
              ) : null}
            </div>

            <TextareaField
              label="Initial note (optional)"
              value={notes}
              onChange={setNotes}
              placeholder="Context for the first follow-up"
            />

            <div className="flex items-center gap-3">
              <Button type="submit" disabled={submitting}>
                {submitting ? "Creating…" : "Create lead"}
              </Button>
              <Link href="/leads" className="text-sm text-ink-muted hover:text-ink">
                Cancel
              </Link>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
