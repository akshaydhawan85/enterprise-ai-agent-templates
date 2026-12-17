import { useState, useEffect, useCallback } from 'react';
import { casesApi } from '../api';
import { Case } from '../types';

interface UseCasesOptions {
  autoLoad?: boolean;
  status?: string;
  reportType?: string;
  isSeriousOnly?: boolean;
  page?: number;
  limit?: number;
}

interface UseCasesReturn {
  cases: Case[];
  loading: boolean;
  error: string | null;
  totalPages: number;
  currentPage: number;
  loadCases: () => Promise<void>;
  getCase: (id: string) => Promise<Case | null>;
  createCase: (data: unknown) => Promise<Case | null>;
  updateCase: (id: string, data: unknown) => Promise<Case | null>;
  triageCase: (id: string) => Promise<Record<string, unknown> | null>;
  processCase: (data: unknown) => Promise<Record<string, unknown> | null>;
  setPage: (page: number) => void;
}

export function useCases(options: UseCasesOptions = {}): UseCasesReturn {
  const { autoLoad = true, status, reportType, isSeriousOnly, page: initialPage = 1, limit = 25 } = options;

  const [cases, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [totalPages, setTotalPages] = useState(1);
  const [currentPage, setCurrentPage] = useState(initialPage);

  const loadCases = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, unknown> = { page: currentPage, limit };
      if (status) params.status = status;
      if (reportType) params.report_type = reportType;
      if (isSeriousOnly) params.is_serious = true;
      const res = await casesApi.list(params);
      setCases(res.data.cases || []);
      setTotalPages(res.data.total_pages || 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load cases');
      setCases([]);
    }
    setLoading(false);
  }, [currentPage, limit, status, reportType, isSeriousOnly]);

  useEffect(() => {
    if (autoLoad) loadCases();
  }, [autoLoad, loadCases]);

  const getCase = useCallback(async (id: string): Promise<Case | null> => {
    try {
      const res = await casesApi.get(id);
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to get case');
      return null;
    }
  }, []);

  const createCase = useCallback(async (data: unknown): Promise<Case | null> => {
    try {
      const res = await casesApi.create(data);
      await loadCases();
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create case');
      return null;
    }
  }, [loadCases]);

  const updateCase = useCallback(async (id: string, data: unknown): Promise<Case | null> => {
    try {
      const res = await casesApi.update(id, data);
      await loadCases();
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update case');
      return null;
    }
  }, [loadCases]);

  const triageCase = useCallback(async (id: string): Promise<Record<string, unknown> | null> => {
    try {
      const res = await casesApi.triage(id);
      await loadCases();
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to triage case');
      return null;
    }
  }, [loadCases]);

  const processCase = useCallback(async (data: unknown): Promise<Record<string, unknown> | null> => {
    try {
      const res = await casesApi.process(data);
      return res.data;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process case');
      return null;
    }
  }, []);

  return {
    cases,
    loading,
    error,
    totalPages,
    currentPage,
    loadCases,
    getCase,
    createCase,
    updateCase,
    triageCase,
    processCase,
    setPage: setCurrentPage,
  };
}

export default useCases;
