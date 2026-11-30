"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { SelectField, TextareaField } from "@/components/crm/form-fields";
import {
  LEAD_STAGES,
  PriorityBadge,
  StageBadge,
  formatDate,
  formatValue,
  stageLabel,
} from "@/components/crm/crm-ui";
import { CrmLoading } from "@/components/crm/resource-states";
import { SalesIntelligenceCard } from "@/components/crm/sales-intelligence-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { useApiResource } from "@/hooks/use-api-resource";
import {
  archiveLead,
  assignLead,
  createActivity,
  deleteLead,
  getLead,
  listActivities,
  listMembers,
  setLeadStage,
  updateLead,
  type ActivityType,
  type Lead,
  type LeadPriority,
  type LeadSource,
} from "@/lib/api/crm";
import { authErrorMessage } from "@/lib/auth/messages";

function EditLeadForm({ lead, onSaved }: { lead: Lead; onSaved: () => void }) {
  const { getAccessToken } = useAuth();
  const [title, setTitle] = useState(lead.title);
  const [priority, setPriority] = useState<LeadPriority>(lead.priority);
  const [source, setSource] = useState<LeadSource>(lead.source);
  const [value, setValue] = useState(
    lead.estimated_value === null ? "" : String(lead.estimated_value),
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getAccessToken();
    if (!token) {
      return;
    }
    if (!title.trim()) {
      setError("The lead title cannot be empty.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await updateLead(token, lead.id, {
        title: title.trim(),
        priority,
        source,
        estimated_value: value ? Number(value) : null,
      });
      onSaved();
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      {error ? <ErrorDisplay message={error} /> : null}
      <Input
        label="Title"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        disabled={saving}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Priority"
          value={priority}
          onChange={(next) => setPriority(next as LeadPriority)}
        >
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </SelectField>
        <SelectField
          label="Source"
          value={source}
          onChange={(next) => setSource(next as LeadSource)}
        >
          <option value="website">Website</option>
          <option value="referral">Referral</option>
          <option value="outbound">Outbound</option>
          <option value="event">Event</option>
          <option value="other">Other</option>
        </SelectField>
        <Input
          label="Estimated value"
          type="number"
          min="0"
          step="100"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          disabled={saving}
        />
      </div>
      <Button type="submit" size="sm" disabled={saving}>
        {saving ? "Saving…" : "Save changes"}
      </Button>
    </form>
  );
}

function ActivityForm({
  leadId,
  onCreated,
}: {
  leadId: string;
  onCreated: () => void;
}) {
  const { getAccessToken } = useAuth();
  const [type, setType] = useState<ActivityType>("note");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = getAccessToken();
    if (!token) {
      return;
    }
    if (!subject.trim()) {
      setError("Add a short subject for the activity.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await createActivity(token, leadId, {
        activity_type: type,
        subject: subject.trim(),
        description: description.trim() || null,
        due_date: dueDate ? new Date(dueDate).toISOString() : null,
      });
      setSubject("");
      setDescription("");
      setDueDate("");
      onCreated();
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3" noValidate>
      {error ? <ErrorDisplay message={error} /> : null}
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectField
          label="Type"
          value={type}
          onChange={(next) => setType(next as ActivityType)}
        >
          <option value="note">Note</option>
          <option value="call">Call</option>
          <option value="email">Email</option>
          <option value="meeting">Meeting</option>
          <option value="task">Task</option>
        </SelectField>
        <Input
          label="Due date (optional)"
          type="datetime-local"
          value={dueDate}
          onChange={(event) => setDueDate(event.target.value)}
          disabled={saving}
        />
      </div>
      <Input
        label="Subject"
        value={subject}
        onChange={(event) => setSubject(event.target.value)}
        disabled={saving}
      />
      <TextareaField
        label="Description (optional)"
        value={description}
        onChange={setDescription}
      />
      <Button type="submit" size="sm" disabled={saving}>
        {saving ? "Adding…" : "Add activity"}
      </Button>
    </form>
  );
}

export default function LeadDetailPage() {
  const params = useParams<{ id: string }>();
  const leadId = params.id;
  const router = useRouter();
  const { getAccessToken, hasPermission } = useAuth();
  const canAssign = hasPermission("sales:assign");
  const canDelete = hasPermission("sales:delete");
  const canUpdate = hasPermission("sales:update");

  const leadLoader = useCallback(
    async (token: string) => (await getLead(token, leadId)).data,
    [leadId],
  );
  const activitiesLoader = useCallback(
    async (token: string) => (await listActivities(token, leadId)).data,
    [leadId],
  );
  const membersLoader = useCallback(
    async (token: string) =>
      canAssign ? (await listMembers(token)).data : [],
    [canAssign],
  );

  const leadResource = useApiResource(leadLoader);
  const activitiesResource = useApiResource(activitiesLoader);
  const membersResource = useApiResource(membersLoader);

  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function runAction(action: (token: string) => Promise<unknown>) {
    const token = getAccessToken();
    if (!token) {
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      await action(token);
      await leadResource.reload();
    } catch (caught) {
      setActionError(authErrorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  if (leadResource.loading && !leadResource.data) {
    return <CrmLoading label="Loading lead…" />;
  }
  if (leadResource.error && !leadResource.data) {
    return (
      <div className="space-y-4">
        <ErrorDisplay message={leadResource.error} />
        <Link href="/leads" className="text-sm text-brand hover:underline">
          Back to leads
        </Link>
      </div>
    );
  }

  const lead = leadResource.data;
  if (!lead) {
    return null;
  }
  const archived = lead.archived_at !== null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-subtle">
        <Link href="/leads" className="hover:text-ink">
          Leads
        </Link>
        <span>/</span>
        <span className="text-ink">{lead.title}</span>
      </div>

      <PageHeader
        title={lead.title}
        description={`${lead.contact_name}${lead.company_name ? ` · ${lead.company_name}` : ""}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StageBadge stage={lead.stage} />
            <PriorityBadge priority={lead.priority} />
            {archived ? <Badge tone="warning">Archived</Badge> : null}
          </div>
        }
      />

      {actionError ? <ErrorDisplay message={actionError} /> : null}

      {archived ? (
        <div className="rounded-control border border-warning-soft bg-warning-soft px-3 py-2 text-sm text-warning">
          This lead is archived. Unarchive is not available yet; create a new lead
          to continue the conversation.
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Contact</dt>
                <dd className="text-ink">{lead.contact_name}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Company</dt>
                <dd className="text-ink">{lead.company_name ?? "—"}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Owner</dt>
                <dd className="text-ink">{lead.assignee_name ?? "Unassigned"}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Estimated value</dt>
                <dd className="text-ink">{formatValue(lead.estimated_value)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Source</dt>
                <dd className="text-ink capitalize">{lead.source}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-subtle">Created</dt>
                <dd className="text-ink">{formatDate(lead.created_at)}</dd>
              </div>
            </dl>

            {!archived ? (
              <div className="mt-5 space-y-3 border-t border-line pt-4">
                <SelectField
                  label="Pipeline stage"
                  value={lead.stage}
                  onChange={(next) =>
                    void runAction((token) =>
                      setLeadStage(token, lead.id, next as (typeof LEAD_STAGES)[number]),
                    )
                  }
                  disabled={busy}
                >
                  {LEAD_STAGES.map((stage) => (
                    <option key={stage} value={stage}>
                      {stageLabel(stage)}
                    </option>
                  ))}
                </SelectField>

                {canAssign ? (
                  <SelectField
                    label="Assigned representative"
                    value={lead.assigned_membership_id ?? ""}
                    onChange={(next) =>
                      void runAction((token) =>
                        assignLead(token, lead.id, next || null),
                      )
                    }
                    disabled={busy}
                  >
                    <option value="">Unassigned</option>
                    {(membersResource.data ?? []).map((member) => (
                      <option key={member.membership_id} value={member.membership_id}>
                        {member.full_name} ({member.role})
                      </option>
                    ))}
                  </SelectField>
                ) : null}

                <div className="flex flex-wrap gap-2 pt-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busy}
                    onClick={() => {
                      if (window.confirm("Archive this lead?")) {
                        void runAction((token) => archiveLead(token, lead.id));
                      }
                    }}
                  >
                    Archive lead
                  </Button>
                  {canDelete ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      onClick={() => {
                        if (!window.confirm("Delete this lead permanently?")) {
                          return;
                        }
                        const token = getAccessToken();
                        if (!token) {
                          return;
                        }
                        void deleteLead(token, lead.id)
                          .then(() => router.push("/leads"))
                          .catch((caught) => setActionError(authErrorMessage(caught)));
                      }}
                    >
                      Delete
                    </Button>
                  ) : null}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Edit lead</CardTitle>
            <CardDescription>
              Update the opportunity details. Changes are saved immediately.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {archived ? (
              <p className="text-sm text-ink-muted">
                Archived leads cannot be edited.
              </p>
            ) : (
              <EditLeadForm
                key={lead.updated_at}
                lead={lead}
                onSaved={() => void leadResource.reload()}
              />
            )}
          </CardContent>
        </Card>
      </div>

      <SalesIntelligenceCard leadId={lead.id} canUpdate={canUpdate} />

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Activity timeline</CardTitle>
            <CardDescription>
              Calls, emails, meetings, notes and tasks for this lead.
            </CardDescription>
          </div>
          <Badge tone="neutral">
            {activitiesResource.data?.length ?? 0} entries
          </Badge>
        </CardHeader>
        <CardContent className="space-y-5">
          {activitiesResource.error ? (
            <ErrorDisplay message={activitiesResource.error} />
          ) : null}

          {!archived ? (
            <ActivityForm
              leadId={lead.id}
              onCreated={() => void activitiesResource.reload()}
            />
          ) : null}

          <div className="border-t border-line pt-4">
            {activitiesResource.loading && !activitiesResource.data ? (
              <p className="text-sm text-ink-muted">Loading activities…</p>
            ) : null}
            {activitiesResource.data && activitiesResource.data.length === 0 ? (
              <p className="text-sm text-ink-muted">No activities yet.</p>
            ) : null}
            {activitiesResource.data && activitiesResource.data.length > 0 ? (
              <ol className="space-y-4">
                {activitiesResource.data.map((activity) => (
                  <li key={activity.id} className="flex gap-3">
                    <span className="mt-1 size-2 shrink-0 rounded-full bg-brand" />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-medium text-ink">
                          {activity.subject}
                        </p>
                        <Badge tone="neutral">{activity.activity_type}</Badge>
                        {activity.due_date ? (
                          <span className="text-xs text-warning">
                            due {formatDate(activity.due_date)}
                          </span>
                        ) : null}
                      </div>
                      {activity.description ? (
                        <p className="mt-1 whitespace-pre-line text-sm text-ink-muted">
                          {activity.description}
                        </p>
                      ) : null}
                      <p className="mt-1 text-xs text-ink-subtle">
                        {formatDate(activity.created_at)}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            ) : null}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
