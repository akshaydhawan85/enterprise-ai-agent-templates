import { useState, useEffect, useCallback } from "react";
import type { ESGMetric, DataPoint, ESGCategory } from "../types";
import { fetchMetrics, createMetric, deleteMetric, createDataPoint, fetchDataPointsByYear } from "../api";

export function useMetrics(category?: ESGCategory) {
  const [metrics, setMetrics] = useState<ESGMetric[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMetrics(category);
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load metrics");
    } finally {
      setLoading(false);
    }
  }, [category]);

  useEffect(() => { load(); }, [load]);

  const addMetric = async (body: Partial<ESGMetric>) => {
    const created = await createMetric(body);
    setMetrics(prev => [...prev, created]);
    return created;
  };

  const removeMetric = async (id: string) => {
    await deleteMetric(id);
    setMetrics(prev => prev.filter(m => m.id !== id));
  };

  return { metrics, loading, error, refresh: load, addMetric, removeMetric };
}

export function useDataPoints(year: number) {
  const [dataPoints, setDataPoints] = useState<DataPoint[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDataPointsByYear(year);
      setDataPoints(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data points");
    } finally {
      setLoading(false);
    }
  }, [year]);

  useEffect(() => { load(); }, [load]);

  const addDataPoint = async (body: Partial<DataPoint>) => {
    const created = await createDataPoint(body);
    setDataPoints(prev => [...prev, created]);
    return created;
  };

  return { dataPoints, loading, error, refresh: load, addDataPoint };
}
