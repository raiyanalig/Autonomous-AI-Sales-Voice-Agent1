import { afterEach, describe, expect, it, vi } from "vitest";

import {
  login,
  logoutAll,
  refreshSession,
  register,
  selectOrganization,
} from "./auth";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

const AUTH_BODY = {
  access_token: "access-token",
  token_type: "bearer",
  expires_in: 900,
  user: {
    id: "user-1",
    full_name: "Test User",
    email: "test@example.com",
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    last_login_at: null,
  },
  active_organization: null,
  organizations: [],
  csrf_token: "csrf-token",
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("auth API client", () => {
  it("posts credentials with cookies enabled on login", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(AUTH_BODY));
    vi.stubGlobal("fetch", fetchMock);

    const result = await login({
      email: "test@example.com",
      password: "CorrectHorseBattery9",
    });

    const call = fetchMock.mock.calls[0];
    expect(call).toBeDefined();
    const init = call?.[1] as RequestInit;
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("include");
    expect(JSON.parse(init.body as string)).toEqual({
      email: "test@example.com",
      password: "CorrectHorseBattery9",
    });
    expect(result.data.access_token).toBe("access-token");
  });

  it("registers with the organization name and cookies enabled", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(AUTH_BODY, 201));
    vi.stubGlobal("fetch", fetchMock);

    await register({
      full_name: "Test User",
      organization_name: "Test Org",
      email: "test@example.com",
      password: "CorrectHorseBattery9",
    });

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.credentials).toBe("include");
    expect(JSON.parse(init.body as string).organization_name).toBe("Test Org");
  });

  it("sends the CSRF header when rotating the refresh token", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(AUTH_BODY));
    vi.stubGlobal("fetch", fetchMock);

    await refreshSession("csrf-from-cookie");

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Record<string, string>;
    expect(headers["X-CSRF-Token"]).toBe("csrf-from-cookie");
    expect(init.credentials).toBe("include");
  });

  it("sends the bearer token when selecting an organization", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(AUTH_BODY));
    vi.stubGlobal("fetch", fetchMock);

    await selectOrganization("access-token", "org-1");

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Record<string, string>;
    expect(headers.Authorization).toBe("Bearer access-token");
    expect(JSON.parse(init.body as string)).toEqual({ organization_id: "org-1" });
  });

  it("calls logout-all with the bearer token", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));
    vi.stubGlobal("fetch", fetchMock);

    await logoutAll("access-token");

    const call = fetchMock.mock.calls[0];
    expect(String(call?.[0])).toContain("/api/v1/auth/logout-all");
    const init = call?.[1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe(
      "Bearer access-token",
    );
  });

  it("surfaces the standardized error envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: "UNAUTHORIZED",
              message: "Invalid email or password.",
              details: [],
              request_id: "req-1",
            },
          },
          401,
        ),
      ),
    );

    await expect(
      login({ email: "test@example.com", password: "wrong" }),
    ).rejects.toMatchObject({
      kind: "http",
      status: 401,
      code: "UNAUTHORIZED",
      requestId: "req-1",
      message: "Invalid email or password.",
    });
  });
});
