import { useState, useCallback } from "react";
import { costsApi } from "../api";
import type { CostEstimate } from "../types";

export function useCosts() {
  const [estimates, setEstimates] = useState<CostEstimate[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchEstimates = useCallback(async (wellId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await costsApi.list(wellId);
      setEstimates(data);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Failed to load cost estimates";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  return { estimates, loading, error, fetchEstimates };
}
