import { useCallback, useEffect, useState } from "react";
import { listInspections, getInspectionStats, createInspection } from "../api";
import type { Inspection } from "../types";

export function useInspections() {
  const [inspections, setInspections] = useState<Inspection[]>([]);
  const [stats, setStats] = useState<{ total: number; passed: number; failed: number; pending: number; pass_rate: number } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchInspections = useCallback(async (params?: Record<string, string>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listInspections(params);
      setInspections(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchStats = useCallback(async () => {
    try {
      const data = await getInspectionStats();
      setStats(data);
    } catch (e: any) {
      setError(e.message);
    }
  }, []);

  const addInspection = useCallback(async (data: any) => {
    const result = await createInspection(data);
    setInspections((prev) => [result, ...prev]);
    return result;
  }, []);

  useEffect(() => {
    fetchInspections();
    fetchStats();
  }, [fetchInspections, fetchStats]);

  return { inspections, stats, loading, error, fetchInspections, fetchStats, addInspection };
}
