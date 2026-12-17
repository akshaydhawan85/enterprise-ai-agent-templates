import { useState, useCallback } from "react";
import { analyzeSpend } from "../api";
import type { SpendAnalytics } from "../types";

export function useAnalytics() {
  const [analytics, setAnalytics] = useState<SpendAnalytics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runSpendAnalysis = useCallback(async (params: {
    fiscal_year?: number;
    category?: string;
    business_unit?: string;
    vendor_id?: string;
  }) => {
    setLoading(true);
    setError(null);
    try {
      const data = await analyzeSpend(params);
      setAnalytics(data);
      return data;
    } catch (e: any) {
      setError(e.message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  return { analytics, loading, error, runSpendAnalysis };
}
