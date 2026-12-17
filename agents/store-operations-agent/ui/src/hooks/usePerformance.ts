import { useEffect, useState, useCallback } from "react";
import { fetchPerformanceMetrics, fetchScorecard } from "../api";
import type { PerformanceMetric, Scorecard } from "../types";

export function usePerformanceMetrics(storeId: string, dateFrom?: string, dateTo?: string) {
  const [metrics, setMetrics] = useState<PerformanceMetric[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchPerformanceMetrics(storeId, dateFrom, dateTo);
      setMetrics(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [storeId, dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load]);

  return { metrics, loading, error, refresh: load };
}

export function useScorecard(storeId: string) {
  const [scorecard, setScorecard] = useState<Scorecard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchScorecard(storeId);
      setScorecard(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [storeId]);

  useEffect(() => {
    load();
  }, [load]);

  return { scorecard, loading, error, refresh: load };
}
