import { useEffect, useState, useCallback } from "react";
import { fetchReviews, fetchConsensus } from "../api";
import type { Review } from "../types";

export function useReviews(params?: { application_id?: string; reviewer_id?: string }) {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchReviews(params)
      .then((res) => setReviews(res.data))
      .catch((err) => setError(err.response?.data?.detail ?? "Failed to load reviews"))
      .finally(() => setLoading(false));
  }, [params?.application_id, params?.reviewer_id]);

  useEffect(() => {
    load();
  }, [load]);

  return { reviews, loading, error, reload: load };
}

export function useConsensus(applicationId: string | undefined) {
  const [consensus, setConsensus] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!applicationId) return;
    setLoading(true);
    fetchConsensus(applicationId)
      .then((res) => setConsensus(res.data))
      .catch(() => setConsensus(null))
      .finally(() => setLoading(false));
  }, [applicationId]);

  return { consensus, loading };
}
