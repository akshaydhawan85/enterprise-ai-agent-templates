import { useState, useEffect, useCallback } from "react";
import { getAssortmentRecommendation } from "../api";
import type { AssortmentRecommendation } from "../types";

interface UseAssortmentReturn {
  recommendation: AssortmentRecommendation | null;
  loading: boolean;
  error: string | null;
  fetchRecommendation: (categoryId: string, clusterId?: string) => Promise<void>;
}

export function useAssortment(): UseAssortmentReturn {
  const [recommendation, setRecommendation] = useState<AssortmentRecommendation | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchRecommendation = useCallback(
    async (categoryId: string, clusterId?: string) => {
      setLoading(true);
      setError(null);
      try {
        const data = await getAssortmentRecommendation(categoryId, clusterId);
        setRecommendation(data);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to fetch recommendation";
        setError(message);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { recommendation, loading, error, fetchRecommendation };
}
