import { useState, useEffect, useCallback } from "react";
import { getRiskSummary, getObligations, getComparison, getReviews } from "../api";
import type { RiskSummary, Review } from "../types";

export function useRiskSummary(contractId: string | null) {
  const [summary, setSummary] = useState<RiskSummary | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!contractId) return;
    setLoading(true);
    getRiskSummary(contractId)
      .then((data) => setSummary(data as RiskSummary))
      .finally(() => setLoading(false));
  }, [contractId]);

  return { summary, loading };
}

export function useReviews(contractId: string | null) {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [loading, setLoading] = useState(false);

  const fetch = useCallback(async () => {
    if (!contractId) return;
    setLoading(true);
    try {
      const data = await getReviews(contractId);
      setReviews(data as Review[]);
    } finally {
      setLoading(false);
    }
  }, [contractId]);

  useEffect(() => { fetch(); }, [fetch]);

  return { reviews, loading, refetch: fetch };
}
