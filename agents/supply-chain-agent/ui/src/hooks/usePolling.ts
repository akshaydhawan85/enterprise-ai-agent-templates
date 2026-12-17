import { useEffect, useRef, useState, useCallback } from "react";

/**
 * Polls a fetcher function at a given interval and returns the latest data.
 */
export function usePolling<T>(
  fetcher: () => Promise<T>,
  intervalMs: number = 10_000,
  enabled: boolean = true,
): { data: T | null; loading: boolean; error: string | null; refresh: () => void } {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const doFetch = useCallback(async () => {
    try {
      const result = await fetcher();
      setData(result);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [fetcher]);

  useEffect(() => {
    if (!enabled) return;

    doFetch();
    timerRef.current = setInterval(doFetch, intervalMs);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [doFetch, intervalMs, enabled]);

  return { data, loading, error, refresh: doFetch };
}
