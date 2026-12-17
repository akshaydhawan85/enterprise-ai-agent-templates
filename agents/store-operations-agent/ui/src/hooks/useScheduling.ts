import { useEffect, useState, useCallback } from "react";
import { fetchSchedules, generateSchedule } from "../api";
import type { GenerateScheduleResult, Schedule } from "../types";

export function useScheduling(storeId: string, weekStart?: string) {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [genResult, setGenResult] = useState<GenerateScheduleResult | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchSchedules(storeId, weekStart);
      setSchedules(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [storeId, weekStart]);

  useEffect(() => {
    load();
  }, [load]);

  const generate = useCallback(
    async (overrideBudget?: number) => {
      if (!weekStart) return;
      setGenerating(true);
      setError(null);
      try {
        const result = await generateSchedule(storeId, weekStart, overrideBudget);
        setGenResult(result);
        await load();
      } catch (err: any) {
        setError(err.message);
      } finally {
        setGenerating(false);
      }
    },
    [storeId, weekStart, load]
  );

  return { schedules, loading, error, generating, genResult, refresh: load, generate };
}
