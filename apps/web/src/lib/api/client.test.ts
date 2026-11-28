import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, buildApiUrl } from "./client";

function jsonResponse(
  body: unknown,
  init: { status?: number; headers?: Record<string, string> } = {},
): Response {
  return new Response(JSON.stringify(body), {
    status: init.status ?? 200,
    headers: { "Content-Type": "application/json", ...init.headers },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("buildApiUrl", () => {
  it("joins the configured base URL and a path", () => {
    expect(buildApiUrl("/api/v1/health/live")).toBe(
      "http://127.0.0.1:8000/api/v1/health/live",
    );
  });

  it("adds a leading slash when the path omits one", () => {
    expect(buildApiUrl("api/v1/health/live")).toBe(
      "http://127.0.0.1:8000/api/v1/health/live",
    );
  });

  it("leaves absolute URLs untouched", () => {
    expect(buildApiUrl("https://api.example.com/health")).toBe(
      "https://api.example.com/health",
    );
  });
});

describe("apiRequest", () => {
  it("returns typed data and the request id from the response header", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          { status: "ok", service: "salespilot-api" },
          { headers: { "x-request-id": "req-0001" } },
        ),
      ),
    );

    const result = await apiRequest<{ status: string; service: string }>(
      "/api/v1/health/live",
    );

    expect(result.data.status).toBe("ok");
    expect(result.data.service).toBe("salespilot-api");
    expect(result.status).toBe(200);
    expect(result.requestId).toBe("req-0001");
  });

  it("sends an Accept header and disables caching", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await apiRequest("/api/v1/health/live");

    const call = fetchMock.mock.calls[0];
    expect(call).toBeDefined();
    const init = call?.[1] as RequestInit;
    const headers = init.headers as Record<string, string>;
    expect(headers.Accept).toBe("application/json");
    expect(init.cache).toBe("no-store");
  });

  it("maps the backend error envelope to an ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: "RESOURCE_NOT_FOUND",
              message: "The requested resource was not found.",
              details: [],
              request_id: "err-0001",
            },
          },
          { status: 404 },
        ),
      ),
    );

    await expect(apiRequest("/api/v1/missing")).rejects.toMatchObject({
      kind: "http",
      status: 404,
      code: "RESOURCE_NOT_FOUND",
      requestId: "err-0001",
      message: "The requested resource was not found.",
    });
  });

  it("falls back to the header request id when the body is not an envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("upstream failure", {
          status: 502,
          headers: { "x-request-id": "gateway-0001" },
        }),
      ),
    );

    const error = await apiRequest("/api/v1/health/live").catch((caught) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      kind: "http",
      status: 502,
      requestId: "gateway-0001",
    });
  });

  it("maps network failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );

    await expect(apiRequest("/api/v1/health/live")).rejects.toMatchObject({
      kind: "network",
    });
  });

  it("times out a request that never responds", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn((_url: string, init?: RequestInit) => {
        return new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        });
      }),
    );

    const request = apiRequest("/api/v1/health/live", { timeoutMs: 25 });
    const assertion = expect(request).rejects.toMatchObject({ kind: "timeout" });

    await vi.advanceTimersByTimeAsync(50);
    await assertion;
  });

  it("reports unreadable successful responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("not json", { status: 200 })),
    );

    await expect(apiRequest("/api/v1/health/live")).rejects.toMatchObject({
      kind: "invalid-response",
      status: 200,
    });
  });
});
