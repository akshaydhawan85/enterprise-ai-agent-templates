import { useState, useEffect, useCallback } from 'react';
import { getRiskMetrics, runScenario } from '../api';
import type { RiskMetrics, ScenarioResult } from '../types';

export function useRiskMetrics(portfolioId: string | null) {
  const [metrics, setMetrics] = useState<RiskMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!portfolioId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await getRiskMetrics(portfolioId);
      setMetrics(res.data);
    } catch (err: any) {
      setError(err.message || 'Failed to load risk metrics');
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { metrics, loading, error, refresh };
}

export function useScenario() {
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(
    async (portfolioId: string, scenarioType: string, parameters: Record<string, unknown>) => {
      setLoading(true);
      setError(null);
      try {
        const res = await runScenario({ portfolio_id: portfolioId, scenario_type: scenarioType, parameters });
        setResult(res.data);
        return res.data;
      } catch (err: any) {
        setError(err.message || 'Scenario failed');
        return null;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { result, loading, error, run };
}
