import { apiRequest, type ApiResponse } from "@/lib/api/client";

export interface LivenessResponse {
  status: "ok";
  service: string;
}

export interface ReadinessResponse {
  status: "ready";
  service: string;
  checks: {
    application: "ready";
  };
}

export interface HealthRequestOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
}

/** `GET /api/v1/health/live` — process liveness. */
export function getLiveness(
  options: HealthRequestOptions = {},
): Promise<ApiResponse<LivenessResponse>> {
  return apiRequest<LivenessResponse>("/api/v1/health/live", options);
}

/** `GET /api/v1/health/ready` — application readiness. */
export function getReadiness(
  options: HealthRequestOptions = {},
): Promise<ApiResponse<ReadinessResponse>> {
  return apiRequest<ReadinessResponse>("/api/v1/health/ready", options);
}
