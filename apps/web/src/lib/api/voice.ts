import { apiRequest, type ApiResponse } from "@/lib/api/client";

export interface VoiceToken {
  token: string;
  url: string;
  room_name: string;
  identity: string;
  expires_in: number;
}

export interface VoiceStatus {
  configured: boolean;
  reachable: boolean;
  url: string;
  agent_name: string;
  active_rooms: number | null;
}

/** Ask the backend for a short-lived, audio-only LiveKit room token. */
export function createVoiceToken(accessToken: string): Promise<ApiResponse<VoiceToken>> {
  return apiRequest<VoiceToken>("/api/v1/voice/token", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function getVoiceStatus(accessToken: string): Promise<ApiResponse<VoiceStatus>> {
  return apiRequest<VoiceStatus>("/api/v1/voice/status", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}
