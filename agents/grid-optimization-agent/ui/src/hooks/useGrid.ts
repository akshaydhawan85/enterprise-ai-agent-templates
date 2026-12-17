import { useEffect, useState, useCallback } from "react";
import { fetchGridStatus } from "../api";
import type { GridStatus } from "../types";

export function useGrid(pollIntervalMs = 10000) {
  const [status, setStatus] = useState<GridStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await fetchGridStatus();
      setStatus(data);
      setError(null);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, pollIntervalMs);
    return () => clearInterval(timer);
  }, [refresh, pollIntervalMs]);

  return { status, error, loading, refresh };
}
