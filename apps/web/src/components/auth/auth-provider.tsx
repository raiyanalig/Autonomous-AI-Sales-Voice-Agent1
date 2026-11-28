"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { ApiError } from "@/lib/api/client";
import {
  getCsrfToken,
  login as loginRequest,
  logout as logoutRequest,
  logoutAll as logoutAllRequest,
  refreshSession as refreshRequest,
  register as registerRequest,
  selectOrganization as selectOrganizationRequest,
  type AuthResponse,
  type AuthUser,
  type LoginInput,
  type MembershipSummary,
  type OrganizationRole,
  type RegisterInput,
} from "@/lib/api/auth";
import { readCookie } from "@/lib/auth/cookies";
import { can, type Permission } from "@/lib/auth/permissions";

const CSRF_COOKIE = "salespilot_csrf";
const REFRESH_LEAD_MS = 60_000;

export type AuthStatus = "loading" | "unauthenticated" | "authenticated";

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  organizations: MembershipSummary[];
  activeOrganization: MembershipSummary | null;
  role: OrganizationRole | null;
  hasPermission: (permission: Permission) => boolean;
  getAccessToken: () => string | null;
  login: (input: LoginInput) => Promise<AuthResponse>;
  register: (input: RegisterInput) => Promise<AuthResponse>;
  logout: () => Promise<void>;
  logoutEverywhere: () => Promise<void>;
  selectOrganization: (organizationId: string) => Promise<AuthResponse>;
  refresh: () => Promise<boolean>;
}

interface AuthState {
  status: AuthStatus;
  user: AuthUser | null;
  organizations: MembershipSummary[];
  activeOrganization: MembershipSummary | null;
}

const INITIAL_STATE: AuthState = {
  status: "loading",
  user: null,
  organizations: [],
  activeOrganization: null,
};

const AuthContext = createContext<AuthContextValue | null>(null);

/**
 * Authentication state for the whole application.
 *
 * The access token lives only in this provider's memory. The refresh token is
 * an HttpOnly cookie the browser sends automatically; JS never sees it. A
 * single in-flight refresh is shared by every caller, so concurrent 401
 * recoveries cannot rotate the same token twice.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(INITIAL_STATE);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);
  const tokenRef = useRef<string | null>(null);
  const refreshInFlight = useRef<Promise<boolean> | null>(null);

  const applyAuth = useCallback((auth: AuthResponse) => {
    tokenRef.current = auth.access_token;
    setState({
      status: "authenticated",
      user: auth.user,
      organizations: auth.organizations,
      activeOrganization: auth.active_organization,
    });
    setExpiresAt(Date.now() + auth.expires_in * 1000);
  }, []);

  const clearAuth = useCallback(() => {
    tokenRef.current = null;
    setExpiresAt(null);
    setState({ status: "unauthenticated", user: null, organizations: [], activeOrganization: null });
  }, []);

  const refresh = useCallback(async (): Promise<boolean> => {
    if (refreshInFlight.current) {
      return refreshInFlight.current;
    }

    const run = (async () => {
      try {
        let csrfToken = readCookie(CSRF_COOKIE);
        if (!csrfToken) {
          const issued = await getCsrfToken();
          csrfToken = issued.data.csrf_token;
        }
        const response = await refreshRequest(csrfToken);
        applyAuth(response.data);
        return true;
      } catch {
        clearAuth();
        return false;
      } finally {
        refreshInFlight.current = null;
      }
    })();

    refreshInFlight.current = run;
    return run;
  }, [applyAuth, clearAuth]);

  useEffect(() => {
    // Restore the session from the HttpOnly refresh cookie after a reload.
    // State is only written after the request settles.
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (state.status !== "authenticated" || expiresAt === null) {
      return;
    }
    const delay = Math.max(expiresAt - Date.now() - REFRESH_LEAD_MS, 10_000);
    const timer = window.setTimeout(() => {
      void refresh();
    }, delay);
    return () => window.clearTimeout(timer);
  }, [state.status, expiresAt, refresh]);

  const login = useCallback(
    async (input: LoginInput) => {
      const response = await loginRequest(input);
      applyAuth(response.data);
      return response.data;
    },
    [applyAuth],
  );

  const register = useCallback(
    async (input: RegisterInput) => {
      const response = await registerRequest(input);
      applyAuth(response.data);
      return response.data;
    },
    [applyAuth],
  );

  const logout = useCallback(async () => {
    const token = tokenRef.current;
    try {
      if (token) {
        await logoutRequest(token);
      }
    } catch {
      // Clearing local state is still correct even if the server call fails.
    } finally {
      clearAuth();
    }
  }, [clearAuth]);

  const logoutEverywhere = useCallback(async () => {
    const token = tokenRef.current;
    try {
      if (token) {
        await logoutAllRequest(token);
      }
    } catch {
      // Ignore: local state must still be cleared.
    } finally {
      clearAuth();
    }
  }, [clearAuth]);

  const selectOrganization = useCallback(
    async (organizationId: string) => {
      const token = tokenRef.current;
      if (!token) {
        throw new ApiError("Your session has expired. Please sign in again.", {
          kind: "http",
          status: 401,
        });
      }
      const response = await selectOrganizationRequest(token, organizationId);
      applyAuth(response.data);
      return response.data;
    },
    [applyAuth],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      ...state,
      role: state.activeOrganization?.role ?? null,
      hasPermission: (permission: Permission) =>
        can(state.activeOrganization?.role ?? null, permission),
      getAccessToken: () => tokenRef.current,
      login,
      register,
      logout,
      logoutEverywhere,
      selectOrganization,
      refresh,
    }),
    [state, login, register, logout, logoutEverywhere, selectOrganization, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
