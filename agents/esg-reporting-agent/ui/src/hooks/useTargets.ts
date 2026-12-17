import { useState, useEffect, useCallback } from "react";
import type { Target, TargetProgress, ESGCategory } from "../types";
import { fetchTargets, createTarget, updateTarget, fetchTargetProgress } from "../api";

export function useTargets(category?: ESGCategory) {
  const [targets, setTargets] = useState<Target[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchTargets(category);
      setTargets(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load targets");
    } finally {
      setLoading(false);
    }
  }, [category]);

  useEffect(() => { load(); }, [load]);

  const addTarget = async (body: Partial<Target>) => {
    const created = await createTarget(body);
    setTargets(prev => [...prev, created]);
    return created;
  };

  const update = async (id: string, body: Partial<Target>) => {
    const updated = await updateTarget(id, body);
    setTargets(prev => prev.map(t => t.id === id ? updated : t));
    return updated;
  };

  const getProgress = async (id: string): Promise<TargetProgress> => {
    return fetchTargetProgress(id);
  };

  return { targets, loading, error, refresh: load, addTarget, update, getProgress };
}
