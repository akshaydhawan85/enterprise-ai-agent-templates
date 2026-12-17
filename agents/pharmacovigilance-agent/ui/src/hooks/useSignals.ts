import { useState, useEffect, useCallback } from 'react';
import { signalsApi, analyticsApi } from '../api';
import { Signal } from '../types';

interface UseSignalsOptions {
  autoLoad?: boolean;
  status?: string;
  priority?: string;
}

interface DisproportionalityResult {
  drug_name: string;
  event_pt: string;
  prr: number;
  chi_squared: number;
  ror: number;
  ror_ci_lower: number;
  ror_ci_upper: number;
  ic: number;
  ic025: number;
  ebgm: number;
  eb05: number;
  signal_detected: boolean;
}

interface UseSignalsReturn {
  signals: Signal[];
  loading: boolean;
  error: string | null;
  loadSignals: () => Promise<void>;
  detectSignal: (drugName: string, eventPt?: string) => Promise<Record<string, unknown> | null>;
  evaluateSignal: (id: string, status: string, notes: string) => Promise<void>;
  getDisproportionality: (drugName: string, eventPt?: string) => Promise<DisproportionalityResult | null>;
}

export function useSignals(options: UseSignalsOptions = {}): UseSignalsReturn {
  const { autoLoad = true, status, priority } = options;

  const [signals, setSignals] = useState<Signal[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSignals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, unknown> = {};
      if (status) params.status = status;
      if (priority) params.priority = priority;
      const res = await signalsApi.list(params);
      setSignals(res.data.signals || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load signals');
      setSignals([]);
    }
    setLoading(false);
  }, [status, priority]);

  useEffect(() => {
    if (autoLoad) loadSignals();
  }, [autoLoad, loadSignals]);

  const detectSignal = useCallback(async (drugName: string, eventPt?: string): Promise<Record<string, unknown> | null> => {
    try {
      const res = await signalsApi.detect({ drug_name: drugName, event_pt: eventPt });
      await loadSignals();
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Signal detection failed');
      return null;
    }
  }, [loadSignals]);

  const evaluateSignal = useCallback(async (id: string, evalStatus: string, notes: string): Promise<void> => {
    try {
      await signalsApi.evaluate(id, { status: evalStatus, notes });
      await loadSignals();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Signal evaluation failed');
    }
  }, [loadSignals]);

  const getDisproportionality = useCallback(async (drugName: string, eventPt?: string): Promise<DisproportionalityResult | null> => {
    try {
      const res = await analyticsApi.disproportionality(drugName, eventPt);
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Disproportionality analysis failed');
      return null;
    }
  }, []);

  return {
    signals,
    loading,
    error,
    loadSignals,
    detectSignal,
    evaluateSignal,
    getDisproportionality,
  };
}

export default useSignals;
