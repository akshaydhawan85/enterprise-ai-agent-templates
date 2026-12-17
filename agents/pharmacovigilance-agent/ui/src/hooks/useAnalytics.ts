import { useState, useEffect, useCallback } from 'react';
import { analyticsApi } from '../api';

interface AnalyticsSummary {
  total_cases: number;
  serious_cases: number;
  active_signals: number;
  pending_reports: number;
  cases_by_status: Record<string, number>;
  cases_by_seriousness: Record<string, number>;
  top_drugs: Array<{ drug_name: string; count: number }>;
  top_events: Array<{ event_pt: string; count: number }>;
  recent_cases: Array<{ id: string; case_number: string; status: string; is_serious: boolean; created_at: string }>;
  compliance_rate: number;
  avg_processing_time_hours: number;
  overdue_cases: number;
}

interface TrendPoint {
  month: string;
  count: number;
  serious: number;
}

interface UseAnalyticsReturn {
  summary: AnalyticsSummary | null;
  trends: TrendPoint[];
  loading: boolean;
  error: string | null;
  loadSummary: () => Promise<void>;
  loadTrends: (drugName?: string, months?: number) => Promise<void>;
  getDisproportionality: (drugName: string, eventPt?: string) => Promise<Record<string, unknown> | null>;
}

export function useAnalytics(autoLoad: boolean = true): UseAnalyticsReturn {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsApi.summary();
      setSummary(res.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load analytics summary');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (autoLoad) loadSummary();
  }, [autoLoad, loadSummary]);

  const loadTrends = useCallback(async (drugName?: string, months: number = 12) => {
    try {
      const res = await analyticsApi.trends(drugName, months);
      setTrends(res.data.trends || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load trends');
    }
  }, []);

  const getDisproportionality = useCallback(async (drugName: string, eventPt?: string): Promise<Record<string, unknown> | null> => {
    try {
      const res = await analyticsApi.disproportionality(drugName, eventPt);
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Disproportionality analysis failed');
      return null;
    }
  }, []);

  return {
    summary,
    trends,
    loading,
    error,
    loadSummary,
    loadTrends,
    getDisproportionality,
  };
}

export default useAnalytics;
