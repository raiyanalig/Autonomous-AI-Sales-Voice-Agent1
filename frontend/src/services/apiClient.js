/**
 * Central HTTP API client for communicating with the SalesPilot AI FastAPI backend.
 * Reads VITE_API_BASE_URL from Vite environment variables, defaulting to http://localhost:8000.
 * When VITE_API_BASE_URL is explicitly set to "" (e.g. behind Nginx reverse proxy),
 * requests use same-origin relative URLs like '/api/v1/...'.
 */

const DEFAULT_API_BASE_URL = 'http://localhost:8000';
const DEFAULT_TIMEOUT_MS = 10000;

const RAW_ENV_API_URL = import.meta.env.VITE_API_BASE_URL;
export const API_BASE_URL = (
  RAW_ENV_API_URL !== undefined ? RAW_ENV_API_URL : DEFAULT_API_BASE_URL
).replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message, { status = null, details = null, isNetworkError = false } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
    this.isNetworkError = isNetworkError;
  }
}

function buildUrl(path) {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

async function fetchWithTimeout(path, options = {}) {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, signal: externalSignal, headers, body, ...rest } = options;
  const controller = new AbortController();
  let didTimeout = false;

  const abortFromExternal = () => controller.abort(externalSignal?.reason);
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener('abort', abortFromExternal, { once: true });
    }
  }

  const timeoutId = setTimeout(() => {
    didTimeout = true;
    controller.abort();
  }, timeoutMs);

  const url = buildUrl(path);
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const mergedHeaders = {
    Accept: 'application/json',
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...headers,
  };

  try {
    const response = await fetch(url, {
      ...rest,
      body,
      signal: controller.signal,
      headers: mergedHeaders,
    });
    return response;
  } catch (error) {
    if (error?.name === 'AbortError') {
      if (didTimeout) {
        throw new ApiError(
          `Request timed out after ${timeoutMs / 1000}s while reaching ${url}.`,
          { isNetworkError: true }
        );
      }
      throw error;
    }

    throw new ApiError(
      `Unable to reach the backend at ${API_BASE_URL || 'current origin'}. Ensure FastAPI is running and CORS is configured.`,
      { isNetworkError: true, details: error?.message || null }
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', abortFromExternal);
    }
  }
}

/**
 * Perform a JSON or FormData request against the backend API with structured error handling.
 */
export async function apiRequest(path, options = {}) {
  const response = await fetchWithTimeout(path, options);
  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const payload = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const message =
      (isJson && (payload?.message || payload?.detail)) ||
      `Request failed with HTTP status ${response.status}`;
    throw new ApiError(message, {
      status: response.status,
      details: payload,
    });
  }

  return payload;
}

/**
 * Perform a request that returns a binary Blob (e.g., synthesized TTS audio) and response metadata headers.
 */
export async function apiBlobRequest(path, options = {}) {
  const response = await fetchWithTimeout(path, {
    ...options,
    headers: {
      Accept: 'audio/mpeg, audio/wav, application/json',
      ...options.headers,
    },
  });

  if (!response.ok) {
    const contentType = response.headers.get('content-type') || '';
    const isJson = contentType.includes('application/json');
    const payload = isJson ? await response.json() : await response.text();
    const message =
      (isJson && (payload?.message || payload?.detail)) ||
      `Audio request failed with HTTP status ${response.status}`;
    throw new ApiError(message, {
      status: response.status,
      details: payload,
    });
  }

  const blob = await response.blob();
  return {
    blob,
    contentType: response.headers.get('content-type') || blob.type || 'audio/mpeg',
    ttsProvider: response.headers.get('x-tts-provider') || 'unknown',
    ttsCache: response.headers.get('x-tts-cache') || 'MISS',
    isMock: response.headers.get('x-voice-mock') === 'true',
  };
}
