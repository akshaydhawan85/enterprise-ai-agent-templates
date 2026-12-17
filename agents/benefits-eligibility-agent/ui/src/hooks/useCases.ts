import { useState, useCallback } from 'react';
import { listCases, getCase, updateCase, approveApplication } from '../api';
import type { Case } from '../types';

export function useCases() {
  const [cases, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchCases = useCallback(async (params?: Record<string, string>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listCases(params);
      setCases(data);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const approve = useCallback(async (applicationId: string) => {
    setLoading(true);
    try {
      const newCases = await approveApplication(applicationId);
      setCases((prev) => [...newCases, ...prev]);
      return newCases;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const update = useCallback(async (caseId: string, payload: Record<string, unknown>) => {
    setLoading(true);
    try {
      const updated = await updateCase(caseId, payload);
      setCases((prev) => prev.map((c) => (c.id === caseId ? updated : c)));
      return updated;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { cases, loading, error, fetchCases, approve, update };
}
