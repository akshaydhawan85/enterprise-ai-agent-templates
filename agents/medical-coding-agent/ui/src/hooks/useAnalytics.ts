/** Hook for analytics data. */

import { useCallback, useEffect, useState } from 'react';
import api from '../api';
import type { AnalyticsSummary } from '../types';

export function useAnalytics(days = 30) {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get('/analytics/summary', { params: { days } });
      setAnalytics(res.data);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load analytics';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [days]);

  useEffect(() => { fetchAnalytics(); }, [fetchAnalytics]);

  return { analytics, loading, error, refresh: fetchAnalytics };
}
