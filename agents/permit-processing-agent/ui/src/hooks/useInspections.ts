import { useState, useEffect, useCallback } from "react";
import { getInspections } from "../api";
import type { Inspection } from "../types";

export function useInspections(applicationId?: string) {
  const [inspections, setInspections] = useState<Inspection[]>([]);
  const [loading, setLoading] = useState(true);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await getInspections(applicationId);
      setInspections(data);
    } catch {
      setInspections([]);
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    fetch();
  }, [fetch]);

  return { inspections, loading, refresh: fetch };
}
