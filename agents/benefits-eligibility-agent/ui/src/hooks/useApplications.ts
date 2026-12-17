import { useState, useEffect, useCallback } from 'react';
import { listApplications, createApplication, submitApplication, getApplication } from '../api';
import type { Application } from '../types';

export function useApplications() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchApplications = useCallback(async (params?: Record<string, string>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listApplications(params);
      setApplications(data);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const create = useCallback(async (payload: Record<string, unknown>) => {
    setLoading(true);
    try {
      const app = await createApplication(payload);
      setApplications((prev) => [app, ...prev]);
      return app;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const submit = useCallback(async (id: string) => {
    setLoading(true);
    try {
      const app = await submitApplication(id);
      setApplications((prev) => prev.map((a) => (a.id === id ? app : a)));
      return app;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { applications, loading, error, fetchApplications, create, submit };
}
