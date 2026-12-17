import { useState, useEffect, useCallback } from 'react';
import { listPortfolios, getPortfolio } from '../api';
import type { Portfolio, Holding, TargetAllocation } from '../types';

export function usePortfolios() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPortfolios();
      setPortfolios(res.data);
    } catch (err: any) {
      setError(err.message || 'Failed to load portfolios');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { portfolios, loading, error, refresh };
}

export function usePortfolioDetail(portfolioId: string | null) {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [targets, setTargets] = useState<TargetAllocation[]>([]);
  const [allocationByClass, setAllocationByClass] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!portfolioId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await getPortfolio(portfolioId);
      setPortfolio(res.data.portfolio);
      setHoldings(res.data.holdings);
      setTargets(res.data.target_allocations);
      setAllocationByClass(res.data.allocation_by_class);
    } catch (err: any) {
      setError(err.message || 'Failed to load portfolio');
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { portfolio, holdings, targets, allocationByClass, loading, error, refresh };
}
