/**
 * Runtime configuration derived from public environment variables.
 *
 * Only `NEXT_PUBLIC_*` values belong here: they are inlined into the browser
 * bundle and must never contain secrets.
 */

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

function normalizeBaseUrl(value: string | undefined): string {
  const candidate = value?.trim();
  if (!candidate) {
    return DEFAULT_API_BASE_URL;
  }
  return candidate.replace(/\/+$/, "");
}

export const env = {
  apiBaseUrl: normalizeBaseUrl(process.env.NEXT_PUBLIC_API_BASE_URL),
  apiTimeoutMs: 5_000,
} as const;
