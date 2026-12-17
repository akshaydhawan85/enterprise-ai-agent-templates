import { useState, useCallback } from "react";
import { getCategoryScorecard, getCategoryTrends } from "../api";
import type { CategoryScorecard } from "../types";

interface UsePerformanceReturn {
  scorecard: CategoryScorecard | null;
  trends: unknown | null;
  loading: boolean;
  error: string | null;
  fetchScorecard: (categoryId: string) => Promise<void>;
  fetchTrends: (categoryId: string) => Promise<void>;
}

export function usePerformance(): UsePerformanceReturn {
  const [scorecard, setScorecard] = useState<CategoryScorecard | null>(null);
  const [trends, setTrends] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchScorecard = useCallback(async (categoryId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await getCategoryScorecard(categoryId);
      setScorecard(data.scorecard);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to fetch scorecard";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchTrends = useCallback(async (categoryId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await getCategoryTrends(categoryId);
      setTrends(data);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to fetch trends";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  return { scorecard, trends, loading, error, fetchScorecard, fetchTrends };
}
