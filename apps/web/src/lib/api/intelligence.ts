import { apiRequest, type ApiResponse } from "@/lib/api/client";

export type LeadClassification = "hot" | "warm" | "cold";
export type CallSentiment = "positive" | "neutral" | "negative";
export type CallIntent = "purchase" | "information" | "objection" | "support" | "other";

export interface Factor {
  label: string;
  points: number;
  reason: string;
  available: boolean;
}

export interface LeadScore {
  id: string;
  lead_id: string;
  language: string;
  score: number;
  classification: LeadClassification;
  explanation: string;
  signals: Record<string, unknown> | null;
  factors: Factor[] | null;
  created_at: string;
  updated_at: string;
}

export interface CallAnalysis {
  id: string;
  lead_id: string;
  activity_id: string | null;
  language: string;
  summary: string;
  sentiment: CallSentiment;
  intent: CallIntent;
  objections: string[] | null;
  buying_signals: string[] | null;
  action_items: string[] | null;
  next_steps: string[] | null;
  created_at: string;
  updated_at: string;
}

export interface LeadIntelligence {
  score: LeadScore | null;
  analyses: CallAnalysis[];
}

function auth(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

/** Current explainable score, qualification and recent call analyses. */
export function getLeadIntelligence(
  token: string,
  leadId: string,
): Promise<ApiResponse<LeadIntelligence>> {
  return apiRequest<LeadIntelligence>(`/api/v1/leads/${leadId}/intelligence`, {
    headers: auth(token),
  });
}

/** Full score history (each recomputation is a snapshot). */
export function getScoreHistory(
  token: string,
  leadId: string,
): Promise<ApiResponse<LeadScore[]>> {
  return apiRequest<LeadScore[]>(`/api/v1/leads/${leadId}/score-history`, {
    headers: auth(token),
  });
}

/** List analysed call transcripts for a lead. */
export function listCallAnalyses(
  token: string,
  leadId: string,
): Promise<ApiResponse<CallAnalysis[]>> {
  return apiRequest<CallAnalysis[]>(`/api/v1/leads/${leadId}/calls`, {
    headers: auth(token),
  });
}

/** Manual retry: recompute the explainable lead score. */
export function analyzeLead(token: string, leadId: string): Promise<ApiResponse<LeadScore>> {
  return apiRequest<LeadScore>(`/api/v1/leads/${leadId}/analyze`, {
    method: "POST",
    headers: auth(token),
  });
}

export interface CallAnalysisInput {
  transcript: string;
  language?: string;
  activity_id?: string | null;
}

/** Persist and analyse a call transcript. */
export function createCallAnalysis(
  token: string,
  leadId: string,
  payload: CallAnalysisInput,
): Promise<ApiResponse<CallAnalysis>> {
  return apiRequest<CallAnalysis>(`/api/v1/leads/${leadId}/call-analysis`, {
    method: "POST",
    headers: auth(token),
    body: payload,
  });
}
