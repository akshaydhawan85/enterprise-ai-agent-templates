import { useState, useEffect, useCallback } from 'react';
import { getPortfolioSummary, getConcentration } from '../api';
import { PortfolioSummary } from '../types';

export function usePortfolioSummary() {
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getPortfolioSummary();
      setSummary(data);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to load portfolio summary');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetch(); }, [fetch]);

  return { summary, loading, error, refetch: fetch };
}

export function useConcentration(dimension: string) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getConcentration(dimension)
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [dimension]);

  return { data, loading };
}
