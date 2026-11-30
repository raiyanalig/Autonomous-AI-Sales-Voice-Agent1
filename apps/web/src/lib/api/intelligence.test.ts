import { afterEach, describe, expect, it, vi } from "vitest";

import {
  analyzeLead,
  createCallAnalysis,
  getLeadIntelligence,
} from "./intelligence";

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function mockFetch(body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(jsonResponse(body));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("sales intelligence API client", () => {
  it("fetches lead intelligence with the bearer token", async () => {
    const fetchMock = mockFetch({ score: null, analyses: [] });

    await getLeadIntelligence("access-token", "lead-1");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads/lead-1/intelligence");
    expect((init.headers as Record<string, string>).Authorization).toBe(
      "Bearer access-token",
    );
  });

  it("POSTs the transcript when analysing a call", async () => {
    const fetchMock = mockFetch({ id: "analysis-1" });

    await createCallAnalysis("access-token", "lead-1", {
      transcript: "We need this soon",
      language: "en",
    });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads/lead-1/call-analysis");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual({
      transcript: "We need this soon",
      language: "en",
    });
  });

  it("triggers a manual re-analysis", async () => {
    const fetchMock = mockFetch({ id: "score-1", score: 80 });

    await analyzeLead("access-token", "lead-1");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads/lead-1/analyze");
    expect(init.method).toBe("POST");
  });
});
