import { useState, useEffect, useCallback } from 'react';
import { analyzeDrift, listProposals, proposeRebalance } from '../api';
import type { DriftAnalysis, RebalanceProposal } from '../types';

export function useDriftAnalysis(portfolioId: string | null) {
  const [drift, setDrift] = useState<DriftAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!portfolioId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await analyzeDrift(portfolioId);
      setDrift(res.data);
    } catch (err: any) {
      setError(err.message || 'Drift analysis failed');
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { drift, loading, error, refresh };
}

export function useProposals(portfolioId: string | null) {
  const [proposals, setProposals] = useState<RebalanceProposal[]>([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!portfolioId) return;
    setLoading(true);
    try {
      const res = await listProposals(portfolioId);
      setProposals(res.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const generate = useCallback(async () => {
    if (!portfolioId) return null;
    const res = await proposeRebalance(portfolioId);
    setProposals((prev) => [res.data, ...prev]);
    return res.data;
  }, [portfolioId]);

  return { proposals, loading, refresh, generate };
}
