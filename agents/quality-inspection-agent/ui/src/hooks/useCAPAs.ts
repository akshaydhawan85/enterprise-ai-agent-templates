import { useCallback, useEffect, useState } from "react";
import { listCAPAs, getCAPAStats, createCAPA, updateCAPA } from "../api";
import type { CAPA } from "../types";

export function useCAPAs() {
  const [capas, setCAPAs] = useState<CAPA[]>([]);
  const [stats, setStats] = useState<{ total: number; open: number; closed: number; overdue: number } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchCAPAs = useCallback(async (params?: Record<string, string>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listCAPAs(params);
      setCAPAs(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchStats = useCallback(async () => {
    try {
      const data = await getCAPAStats();
      setStats(data);
    } catch (e: any) {
      setError(e.message);
    }
  }, []);

  const addCAPA = useCallback(async (data: any) => {
    const result = await createCAPA(data);
    setCAPAs((prev) => [result, ...prev]);
    return result;
  }, []);

  const editCAPA = useCallback(async (id: string, data: any) => {
    const result = await updateCAPA(id, data);
    setCAPAs((prev) => prev.map((c) => (c.id === id ? result : c)));
    return result;
  }, []);

  useEffect(() => {
    fetchCAPAs();
    fetchStats();
  }, [fetchCAPAs, fetchStats]);

  return { capas, stats, loading, error, fetchCAPAs, fetchStats, addCAPA, editCAPA };
}
