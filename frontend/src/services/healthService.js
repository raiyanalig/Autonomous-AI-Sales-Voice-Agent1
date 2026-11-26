import { apiRequest } from './apiClient';

/**
 * Fetch the backend health check payload from GET /api/v1/health.
 *
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<{ status: string, application: string, latencyMs: number }>}
 */
export async function fetchHealthStatus(options = {}) {
  const startedAt = performance.now();
  const data = await apiRequest('/api/v1/health', {
    method: 'GET',
    signal: options.signal,
  });
  const latencyMs = Math.round(performance.now() - startedAt);

  return {
    ...data,
    latencyMs,
  };
}
