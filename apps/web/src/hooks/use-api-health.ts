"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { getLiveness } from "@/lib/api/health";

export type ApiHealthStatus = "loading" | "connected" | "unavailable";

export interface ApiHealthState {
  status: ApiHealthStatus;
  service: string | null;
  latencyMs: number | null;
  requestId: string | null;
  checkedAt: string | null;
  errorCode: string | null;
  errorMessage: string | null;
}

const INITIAL_STATE: ApiHealthState = {
  status: "loading",
  service: null,
  latencyMs: null,
  requestId: null,
  checkedAt: null,
  errorCode: null,
  errorMessage: null,
};

/**
 * Check API liveness on mount and on explicit retry only.
 *
 * The status reflects an actual response from the backend — never the fact
 * that the React tree rendered. State is only updated after the request
 * settles, so the effect never triggers a synchronous re-render.
 */
export function useApiHealth() {
  const [state, setState] = useState<ApiHealthState>(INITIAL_STATE);
  const requestRef = useRef(0);

  const fetchHealth = useCallback(async () => {
    const requestNumber = ++requestRef.current;
    const startedAt = performance.now();

    try {
      const { data, requestId } = await getLiveness();
      if (requestNumber !== requestRef.current) {
        return;
      }
      if (data.status !== "ok") {
        throw new ApiError("The API reported an unexpected status.", {
          kind: "invalid-response",
        });
      }
      setState({
        status: "connected",
        service: data.service,
        latencyMs: Math.round(performance.now() - startedAt),
        requestId,
        checkedAt: new Date().toISOString(),
        errorCode: null,
        errorMessage: null,
      });
    } catch (error) {
      if (requestNumber !== requestRef.current) {
        return;
      }
      const apiError = error instanceof ApiError ? error : null;
      setState({
        status: "unavailable",
        service: null,
        latencyMs: null,
        requestId: apiError?.requestId ?? null,
        checkedAt: new Date().toISOString(),
        errorCode: apiError?.code ?? apiError?.kind ?? "unknown",
        errorMessage:
          apiError?.message ?? "The API status could not be determined.",
      });
    }
  }, []);

  const retry = useCallback(() => {
    setState((previous) => ({
      ...previous,
      status: "loading",
      errorCode: null,
      errorMessage: null,
    }));
    void fetchHealth();
  }, [fetchHealth]);

  useEffect(() => {
    // State is only written after the request settles, so this does not cause
    // a synchronous cascading render; the compiler rule cannot see across the
    // async boundary inside fetchHealth.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void fetchHealth();
    return () => {
      requestRef.current += 1;
    };
  }, [fetchHealth]);

  return { state, retry };
}
