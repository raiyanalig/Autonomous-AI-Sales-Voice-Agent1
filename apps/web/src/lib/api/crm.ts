import { apiRequest, type ApiResponse } from "@/lib/api/client";

export const CRM_PREFIX = "/api/v1";

export type LeadStage =
  | "new"
  | "contacted"
  | "qualified"
  | "demo_scheduled"
  | "proposal"
  | "won"
  | "lost";

export type LeadPriority = "low" | "medium" | "high";
export type LeadSource = "website" | "referral" | "outbound" | "event" | "other";
export type PreferredLanguage = "english" | "hindi";
export type ActivityType = "call" | "email" | "meeting" | "note" | "task";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Company {
  id: string;
  name: string;
  website: string | null;
  industry: string | null;
  created_at: string;
  updated_at: string;
}

export interface Contact {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  job_title: string | null;
  company_id: string | null;
  company_name: string | null;
  preferred_language: PreferredLanguage;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  contact_id: string;
  contact_name: string;
  company_id: string | null;
  company_name: string | null;
  title: string;
  source: LeadSource;
  priority: LeadPriority;
  stage: LeadStage;
  assigned_membership_id: string | null;
  assignee_name: string | null;
  estimated_value: number | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Activity {
  id: string;
  lead_id: string;
  activity_type: ActivityType;
  subject: string;
  description: string | null;
  due_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface PipelineStage {
  stage: LeadStage;
  label: string;
  order: number;
}

export interface StageSummary {
  stage: LeadStage;
  label: string;
  count: number;
  value: number;
}

export interface Overview {
  companies: number;
  contacts: number;
  leads_total: number;
  leads_open: number;
  leads_archived: number;
  pipeline_value: number;
  stages: StageSummary[];
  recent_activities: {
    id: string;
    lead_id: string;
    lead_title: string;
    activity_type: ActivityType;
    subject: string;
    created_at: string;
  }[];
}

export interface ListParams {
  q?: string;
  limit?: number;
  offset?: number;
}

export interface LeadListParams extends ListParams {
  stage?: LeadStage;
  include_archived?: boolean;
}

function queryString(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

// ------------------------------------------------------------------- overview
export function getOverview(token: string): Promise<ApiResponse<Overview>> {
  return apiRequest<Overview>(`${CRM_PREFIX}/crm/overview`, {
    headers: authHeaders(token),
  });
}

export function getPipeline(token: string): Promise<ApiResponse<PipelineStage[]>> {
  return apiRequest<PipelineStage[]>(`${CRM_PREFIX}/crm/pipeline`, {
    headers: authHeaders(token),
  });
}

// ------------------------------------------------------------------ companies
export function listCompanies(
  token: string,
  params: ListParams = {},
): Promise<ApiResponse<Page<Company>>> {
  return apiRequest<Page<Company>>(
    `${CRM_PREFIX}/companies${queryString({ ...params })}`,
    { headers: authHeaders(token) },
  );
}

export function createCompany(
  token: string,
  payload: { name: string; website?: string | null; industry?: string | null },
): Promise<ApiResponse<Company>> {
  return apiRequest<Company>(`${CRM_PREFIX}/companies`, {
    method: "POST",
    body: payload,
    headers: authHeaders(token),
  });
}

export function deleteCompany(
  token: string,
  companyId: string,
): Promise<ApiResponse<unknown>> {
  return apiRequest<unknown>(`${CRM_PREFIX}/companies/${companyId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

// ------------------------------------------------------------------- contacts
export function listContacts(
  token: string,
  params: ListParams = {},
): Promise<ApiResponse<Page<Contact>>> {
  return apiRequest<Page<Contact>>(
    `${CRM_PREFIX}/contacts${queryString({ ...params })}`,
    { headers: authHeaders(token) },
  );
}

export interface ContactInput {
  full_name: string;
  email?: string | null;
  phone?: string | null;
  job_title?: string | null;
  company_id?: string | null;
  preferred_language?: PreferredLanguage;
}

export function createContact(
  token: string,
  payload: ContactInput,
): Promise<ApiResponse<Contact>> {
  return apiRequest<Contact>(`${CRM_PREFIX}/contacts`, {
    method: "POST",
    body: payload,
    headers: authHeaders(token),
  });
}

export function deleteContact(
  token: string,
  contactId: string,
): Promise<ApiResponse<unknown>> {
  return apiRequest<unknown>(`${CRM_PREFIX}/contacts/${contactId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

// ---------------------------------------------------------------------- leads
export function listLeads(
  token: string,
  params: LeadListParams = {},
): Promise<ApiResponse<Page<Lead>>> {
  return apiRequest<Page<Lead>>(`${CRM_PREFIX}/leads${queryString({ ...params })}`, {
    headers: authHeaders(token),
  });
}

export function getLead(token: string, leadId: string): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads/${leadId}`, {
    headers: authHeaders(token),
  });
}

export interface LeadInput {
  contact_id: string;
  title: string;
  company_id?: string | null;
  source?: LeadSource;
  priority?: LeadPriority;
  stage?: LeadStage;
  assigned_membership_id?: string | null;
  estimated_value?: number | null;
}

export function createLead(
  token: string,
  payload: LeadInput,
): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads`, {
    method: "POST",
    body: payload,
    headers: authHeaders(token),
  });
}

export function updateLead(
  token: string,
  leadId: string,
  payload: Partial<Omit<LeadInput, "contact_id" | "assigned_membership_id">>,
): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads/${leadId}`, {
    method: "PATCH",
    body: payload,
    headers: authHeaders(token),
  });
}

export function setLeadStage(
  token: string,
  leadId: string,
  stage: LeadStage,
): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads/${leadId}/stage`, {
    method: "PATCH",
    body: { stage },
    headers: authHeaders(token),
  });
}

export function assignLead(
  token: string,
  leadId: string,
  membershipId: string | null,
): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads/${leadId}/assignment`, {
    method: "PATCH",
    body: { assigned_membership_id: membershipId },
    headers: authHeaders(token),
  });
}

export function archiveLead(token: string, leadId: string): Promise<ApiResponse<Lead>> {
  return apiRequest<Lead>(`${CRM_PREFIX}/leads/${leadId}/archive`, {
    method: "POST",
    headers: authHeaders(token),
  });
}

export function deleteLead(token: string, leadId: string): Promise<ApiResponse<unknown>> {
  return apiRequest<unknown>(`${CRM_PREFIX}/leads/${leadId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

// ------------------------------------------------------------------- members
export interface Member {
  membership_id: string;
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  status: string;
}

export function listMembers(token: string): Promise<ApiResponse<Member[]>> {
  return apiRequest<Member[]>("/api/v1/organizations/current/members", {
    headers: authHeaders(token),
  });
}

// ------------------------------------------------------------------ activities
export function listActivities(
  token: string,
  leadId: string,
): Promise<ApiResponse<Activity[]>> {
  return apiRequest<Activity[]>(`${CRM_PREFIX}/leads/${leadId}/activities`, {
    headers: authHeaders(token),
  });
}

export interface ActivityInput {
  activity_type: ActivityType;
  subject: string;
  description?: string | null;
  due_date?: string | null;
}

export function createActivity(
  token: string,
  leadId: string,
  payload: ActivityInput,
): Promise<ApiResponse<Activity>> {
  return apiRequest<Activity>(`${CRM_PREFIX}/leads/${leadId}/activities`, {
    method: "POST",
    body: payload,
    headers: authHeaders(token),
  });
}
