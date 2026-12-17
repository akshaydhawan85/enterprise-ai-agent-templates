import { useState, useEffect, useCallback } from "react";
import { getReviews } from "../api";
import type { Review } from "../types";

export function useReviews(applicationId?: string) {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [loading, setLoading] = useState(true);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await getReviews(applicationId);
      setReviews(data);
    } catch {
      setReviews([]);
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    fetch();
  }, [fetch]);

  return { reviews, loading, refresh: fetch };
}
