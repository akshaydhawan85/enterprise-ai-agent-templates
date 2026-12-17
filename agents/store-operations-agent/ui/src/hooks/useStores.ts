import { useEffect, useState, useCallback } from "react";
import { fetchStores, fetchStore, fetchEmployees } from "../api";
import type { Employee, Store } from "../types";

export function useStores(filters?: { district?: string; region?: string }) {
  const [stores, setStores] = useState<Store[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchStores(filters);
      setStores(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filters?.district, filters?.region]);

  useEffect(() => {
    load();
  }, [load]);

  return { stores, loading, error, refresh: load };
}

export function useStore(storeId: string) {
  const [store, setStore] = useState<Store | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchStore(storeId)
      .then(setStore)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [storeId]);

  return { store, loading, error };
}

export function useEmployees(storeId: string) {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchEmployees(storeId);
      setEmployees(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [storeId]);

  useEffect(() => {
    load();
  }, [load]);

  return { employees, loading, error, refresh: load };
}
