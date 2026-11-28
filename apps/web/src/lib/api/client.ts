import { env } from "@/config/env";

export type ApiErrorKind =
  | "network"
  | "timeout"
  | "cancelled"
  | "http"
  | "invalid-response";

export interface ApiErrorDetail {
  field: string | null;
  message: string;
  type: string | null;
}

interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: ApiErrorDetail[];
    request_id: string;
  };
}

interface ApiErrorOptions {
  kind: ApiErrorKind;
  status?: number | null;
  code?: string | null;
  requestId?: string | null;
  details?: ApiErrorDetail[];
  cause?: unknown;
}

/** Normalized error raised for every failed API call. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string | null;
  readonly requestId: string | null;
  readonly details: ApiErrorDetail[];

  constructor(message: string, options: ApiErrorOptions) {
    super(message, { cause: options.cause });
    this.name = "ApiError";
    this.kind = options.kind;
    this.status = options.status ?? null;
    this.code = options.code ?? null;
    this.requestId = options.requestId ?? null;
    this.details = options.details ?? [];
  }
}

export interface ApiResponse<T> {
  data: T;
  status: number;
  requestId: string | null;
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  timeoutMs?: number;
  signal?: AbortSignal;
  /** Send browser cookies (required for the refresh-token flow). */
  credentials?: RequestCredentials;
  /** Bearer access token for authenticated endpoints. */
  accessToken?: string;
}

export function buildApiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) {
    return path;
  }
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${env.apiBaseUrl}${normalizedPath}`;
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const error = (value as { error?: unknown }).error;
  return (
    typeof error === "object" &&
    error !== null &&
    "message" in error &&
    typeof (error as { message?: unknown }).message === "string"
  );
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === "AbortError") ||
    (typeof error === "object" &&
      error !== null &&
      "name" in error &&
      (error as { name?: unknown }).name === "AbortError")
  );
}

/**
 * Perform a typed JSON request against the API.
 *
 * A single place owns the base URL, timeout, request ID extraction and error
 * normalization, so components never talk to `fetch` or the backend directly.
 */
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<ApiResponse<T>> {
  const {
    method = "GET",
    body,
    headers,
    timeoutMs = env.apiTimeoutMs,
    signal,
    credentials = "same-origin",
    accessToken,
  } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const forwardAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", forwardAbort);
    }
  }

  try {
    const response = await fetch(buildApiUrl(path), {
      method,
      credentials,
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...headers,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
      cache: "no-store",
    });

    const headerRequestId = response.headers.get("x-request-id");

    if (!response.ok) {
      const payload = await readJson(response);
      const envelope = isErrorEnvelope(payload) ? payload.error : null;
      throw new ApiError(
        envelope?.message ?? `The API responded with status ${response.status}.`,
        {
          kind: "http",
          status: response.status,
          code: envelope?.code ?? null,
          requestId: envelope?.request_id ?? headerRequestId,
          details: envelope?.details ?? [],
        },
      );
    }

    const payload = await readJson(response);
    if (payload === undefined) {
      throw new ApiError("The API returned an unreadable response.", {
        kind: "invalid-response",
        status: response.status,
        requestId: headerRequestId,
      });
    }

    return { data: payload as T, status: response.status, requestId: headerRequestId };
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (isAbortError(error)) {
      if (signal?.aborted) {
        throw new ApiError("The request was cancelled.", {
          kind: "cancelled",
          cause: error,
        });
      }
      throw new ApiError(`The API did not respond within ${timeoutMs} ms.`, {
        kind: "timeout",
        cause: error,
      });
    }
    throw new ApiError("The API could not be reached.", {
      kind: "network",
      cause: error,
    });
  } finally {
    clearTimeout(timeoutId);
    signal?.removeEventListener("abort", forwardAbort);
  }
}
