import { useState, useEffect, useCallback } from 'react';
import { getRiskAssessments, assessRisk, runScenarios } from '../api';
import { RiskAssessment, ScenarioResult } from '../types';

export function useRiskAssessments(caseId: string | undefined) {
  const [assessments, setAssessments] = useState<RiskAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async () => {
    if (!caseId) { setLoading(false); return; }
    setLoading(true);
    try {
      const data = await getRiskAssessments(caseId);
      setAssessments(data);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to load assessments');
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => { fetch(); }, [fetch]);

  const runAssessment = async (factors?: Record<string, number>) => {
    if (!caseId) return null;
    const result = await assessRisk({ case_id: caseId, factors });
    setAssessments(prev => [result, ...prev]);
    return result;
  };

  return { assessments, loading, error, refetch: fetch, runAssessment };
}

export function useScenarios() {
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (params: Record<string, any>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await runScenarios(params);
      setResult(data);
      return data;
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to run scenarios');
      return null;
    } finally {
      setLoading(false);
    }
  };

  return { result, loading, error, run };
}
