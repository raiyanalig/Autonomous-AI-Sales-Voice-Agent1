"use client";

import { useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { ApiError } from "@/lib/api/client";
import { authErrorMessage } from "@/lib/auth/messages";

export interface ApiResource<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

/**
 * Load one API resource for the signed-in user.
 *
 * The loader must be stable (wrap it in useCallback). Requests only run when
 * the user is authenticated; errors are converted to safe messages.
 */
export function useApiResource<T>(
  loader: (token: string) => Promise<T>,
): ApiResource<T> {
  const { status, getAccessToken } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setData(await loader(token));
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? authErrorMessage(caught)
          : "Could not load this data.",
      );
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, loader]);

  useEffect(() => {
    if (status !== "authenticated") {
      return;
    }
    // State is only written after the request settles.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
  }, [status, reload]);

  return { data, loading, error, reload };
}
