import { apiRequest, type ApiResponse } from "@/lib/api/client";

export const AUTH_PREFIX = "/api/v1/auth";

export type OrganizationRole = "owner" | "admin" | "manager" | "representative";
export type MembershipStatus = "active" | "suspended";
export type OrganizationStatus = "active" | "suspended";

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface MembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  organization_status: OrganizationStatus;
  role: OrganizationRole;
  status: MembershipStatus;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
  active_organization: MembershipSummary | null;
  organizations: MembershipSummary[];
  csrf_token: string;
}

export interface MeResponse {
  user: AuthUser;
  active_organization: MembershipSummary | null;
  organizations: MembershipSummary[];
}

export interface RegisterInput {
  full_name: string;
  email: string;
  password: string;
  organization_name: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

const COOKIE_FLOW = { credentials: "include" } as const;

export function login(input: LoginInput): Promise<ApiResponse<AuthResponse>> {
  return apiRequest<AuthResponse>(`${AUTH_PREFIX}/login`, {
    method: "POST",
    body: input,
    ...COOKIE_FLOW,
  });
}

export function register(input: RegisterInput): Promise<ApiResponse<AuthResponse>> {
  return apiRequest<AuthResponse>(`${AUTH_PREFIX}/register`, {
    method: "POST",
    body: input,
    ...COOKIE_FLOW,
  });
}

/** Rotate the refresh token. Requires the double-submit CSRF header. */
export function refreshSession(
  csrfToken: string,
): Promise<ApiResponse<AuthResponse>> {
  return apiRequest<AuthResponse>(`${AUTH_PREFIX}/refresh`, {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
    ...COOKIE_FLOW,
  });
}

/** Issue (or re-issue) the readable CSRF cookie. */
export function getCsrfToken(): Promise<ApiResponse<{ csrf_token: string }>> {
  return apiRequest<{ csrf_token: string }>(`${AUTH_PREFIX}/csrf`, {
    method: "POST",
    ...COOKIE_FLOW,
  });
}

export function selectOrganization(
  accessToken: string,
  organizationId: string,
): Promise<ApiResponse<AuthResponse>> {
  return apiRequest<AuthResponse>(`${AUTH_PREFIX}/select-organization`, {
    method: "POST",
    body: { organization_id: organizationId },
    headers: { Authorization: `Bearer ${accessToken}` },
    ...COOKIE_FLOW,
  });
}

export function logout(accessToken: string): Promise<ApiResponse<{ status: string }>> {
  return apiRequest<{ status: string }>(`${AUTH_PREFIX}/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    ...COOKIE_FLOW,
  });
}

export function logoutAll(
  accessToken: string,
): Promise<ApiResponse<{ status: string }>> {
  return apiRequest<{ status: string }>(`${AUTH_PREFIX}/logout-all`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    ...COOKIE_FLOW,
  });
}

export function getMe(accessToken: string): Promise<ApiResponse<MeResponse>> {
  return apiRequest<MeResponse>(`${AUTH_PREFIX}/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    ...COOKIE_FLOW,
  });
}
