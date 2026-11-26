import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchHealthStatus } from '../services/healthService';

/**
 * Hook that queries the FastAPI /api/v1/health endpoint and tracks connection state.
 */
export function useBackendHealth() {
  const [state, setState] = useState({
    status: 'checking', // 'checking' | 'connected' | 'error'
    data: null,
    error: null,
    lastCheckedAt: null,
  });

  const activeControllerRef = useRef(null);

  const checkHealth = useCallback(async () => {
    if (activeControllerRef.current) {
      activeControllerRef.current.abort();
    }

    const controller = new AbortController();
    activeControllerRef.current = controller;

    setState((prev) => ({
      ...prev,
      status: 'checking',
      error: null,
    }));

    try {
      const result = await fetchHealthStatus({ signal: controller.signal });
      if (controller.signal.aborted) return;

      setState({
        status: result.status === 'healthy' ? 'connected' : 'error',
        data: result,
        error: null,
        lastCheckedAt: new Date(),
      });
    } catch (error) {
      if (error?.name === 'AbortError' && !error?.isNetworkError) {
        return;
      }

      setState({
        status: 'error',
        data: null,
        error: error?.message || 'Failed to connect to backend.',
        lastCheckedAt: new Date(),
      });
    }
  }, []);

  useEffect(() => {
    checkHealth();

    return () => {
      if (activeControllerRef.current) {
        activeControllerRef.current.abort();
      }
    };
  }, [checkHealth]);

  return {
    ...state,
    isChecking: state.status === 'checking',
    refresh: checkHealth,
  };
}
