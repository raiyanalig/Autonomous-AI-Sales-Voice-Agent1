import { afterEach, describe, expect, it, vi } from "vitest";

import { createVoiceToken, getVoiceStatus } from "./voice";

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("voice API client", () => {
  it("requests a token with the bearer access token", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        token: "livekit-jwt",
        url: "ws://localhost:7880",
        room_name: "voice-abc",
        identity: "member-1",
        expires_in: 600,
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await createVoiceToken("access-token");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/voice/token");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>).Authorization).toBe(
      "Bearer access-token",
    );
    expect(response.data.room_name).toBe("voice-abc");
  });

  it("loads voice status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({
          configured: true,
          reachable: true,
          url: "ws://localhost:7880",
          agent_name: "salespilot-voice-agent",
          active_rooms: 0,
        }),
      ),
    );

    const response = await getVoiceStatus("access-token");

    expect(response.data.configured).toBe(true);
    expect(response.data.reachable).toBe(true);
    expect(response.data.agent_name).toBe("salespilot-voice-agent");
  });
});
