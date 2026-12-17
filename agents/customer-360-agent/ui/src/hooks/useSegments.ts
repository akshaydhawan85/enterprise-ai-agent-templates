import { useState, useEffect, useCallback } from "react";
import { getSegments, runSegmentation } from "../api";
import type { Segment, PaginatedResponse } from "../types";

export function useSegments(segmentType?: string) {
  const [data, setData] = useState<PaginatedResponse<Segment> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getSegments(1, 50, segmentType);
      setData(result);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [segmentType]);

  useEffect(() => {
    load();
  }, [load]);

  const run = useCallback(
    async (type: string, lookbackDays = 365) => {
      const result = await runSegmentation(type, lookbackDays);
      await load();
      return result;
    },
    [load]
  );

  return { data, loading, error, reload: load, run };
}
