import { useState, useEffect, useCallback } from 'react';
import { listCases, getCase, createCase, updateCase } from '../api';
import { Case } from '../types';

export function useCases(params?: Record<string, any>) {
  const [cases, setCases] = useState<Case[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listCases(params);
      setCases(data.cases || []);
      setTotal(data.total || 0);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to load cases');
    } finally {
      setLoading(false);
    }
  }, [JSON.stringify(params)]);

  useEffect(() => { fetch(); }, [fetch]);

  return { cases, total, loading, error, refetch: fetch };
}

export function useCase(id: string | undefined) {
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) { setLoading(false); return; }
    setLoading(true);
    getCase(id)
      .then(setCaseData)
      .catch((err: any) => setError(err.response?.data?.error || 'Failed to load case'))
      .finally(() => setLoading(false));
  }, [id]);

  const update = async (data: Record<string, any>) => {
    if (!id) return;
    const updated = await updateCase(id, data);
    setCaseData(updated);
    return updated;
  };

  return { caseData, loading, error, update };
}

export function useCreateCase() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const create = async (data: Record<string, any>): Promise<Case | null> => {
    setLoading(true);
    setError(null);
    try {
      return await createCase(data);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to create case');
      return null;
    } finally {
      setLoading(false);
    }
  };

  return { create, loading, error };
}
