import { afterEach, describe, expect, it, vi } from "vitest";

import {
  assignLead,
  createLead,
  getOverview,
  listLeads,
  setLeadStage,
} from "./crm";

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

describe("CRM API client", () => {
  it("sends filters and the bearer token when listing leads", async () => {
    const fetchMock = mockFetch({ items: [], total: 0, limit: 25, offset: 50 });

    await listLeads("access-token", {
      q: "acme",
      stage: "qualified",
      include_archived: false,
      limit: 25,
      offset: 50,
    });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads?");
    expect(url).toContain("q=acme");
    expect(url).toContain("stage=qualified");
    expect(url).toContain("include_archived=false");
    expect(url).toContain("offset=50");
    expect((init.headers as Record<string, string>).Authorization).toBe(
      "Bearer access-token",
    );
  });

  it("creates a lead with a JSON body", async () => {
    const fetchMock = mockFetch({ id: "lead-1" });

    await createLead("access-token", {
      title: "Acme demo",
      contact_id: "contact-1",
      priority: "high",
      estimated_value: 12000,
    });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({
      title: "Acme demo",
      contact_id: "contact-1",
      priority: "high",
      estimated_value: 12000,
    });
  });

  it("moves a lead through a dedicated stage endpoint", async () => {
    const fetchMock = mockFetch({ id: "lead-1", stage: "won" });

    await setLeadStage("access-token", "lead-1", "won");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads/lead-1/stage");
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(String(init.body))).toEqual({ stage: "won" });
  });

  it("can unassign a lead explicitly", async () => {
    const fetchMock = mockFetch({ id: "lead-1" });

    await assignLead("access-token", "lead-1", null);

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/leads/lead-1/assignment");
    expect(JSON.parse(String(init.body))).toEqual({
      assigned_membership_id: null,
    });
  });

  it("loads real overview metrics", async () => {
    mockFetch({
      companies: 2,
      contacts: 3,
      leads_total: 4,
      leads_open: 3,
      leads_archived: 1,
      pipeline_value: 9000,
      stages: [],
      recent_activities: [],
    });

    const response = await getOverview("access-token");
    expect(response.data.leads_open).toBe(3);
    expect(response.data.pipeline_value).toBe(9000);
  });
});
