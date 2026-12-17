/** Hook for encounter CRUD operations. */

import { useCallback, useEffect, useState } from 'react';
import api from '../api';
import type { Encounter, EncounterListItem } from '../types';

export function useEncounters(statusFilter?: string) {
  const [encounters, setEncounters] = useState<EncounterListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchEncounters = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (statusFilter) params.status = statusFilter;
      const res = await api.get('/encounters', { params });
      setEncounters(res.data);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load encounters';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => { fetchEncounters(); }, [fetchEncounters]);

  const getEncounter = useCallback(async (id: string): Promise<Encounter> => {
    const res = await api.get(`/encounters/${id}`);
    return res.data;
  }, []);

  const createEncounter = useCallback(async (data: Record<string, unknown>): Promise<Encounter> => {
    const res = await api.post('/encounters/', data);
    await fetchEncounters();
    return res.data;
  }, [fetchEncounters]);

  const updateEncounter = useCallback(async (id: string, data: Record<string, unknown>): Promise<Encounter> => {
    const res = await api.patch(`/encounters/${id}`, data);
    await fetchEncounters();
    return res.data;
  }, [fetchEncounters]);

  const deleteEncounter = useCallback(async (id: string): Promise<void> => {
    await api.delete(`/encounters/${id}`);
    await fetchEncounters();
  }, [fetchEncounters]);

  return { encounters, loading, error, fetchEncounters, getEncounter, createEncounter, updateEncounter, deleteEncounter };
}
