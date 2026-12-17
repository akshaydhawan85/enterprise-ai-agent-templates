import { useState, useEffect, useCallback } from "react";
import { getCustomers, getCustomerProfile } from "../api";
import type { Customer, CustomerProfile, PaginatedResponse } from "../types";

export function useCustomers(initialPage = 1, pageSize = 20) {
  const [data, setData] = useState<PaginatedResponse<Customer> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(initialPage);
  const [search, setSearch] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getCustomers(page, pageSize, search || undefined);
      setData(result);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, search]);

  useEffect(() => {
    load();
  }, [load]);

  return { data, loading, error, page, setPage, search, setSearch, reload: load };
}

export function useCustomerProfile(customerId: string | null) {
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!customerId) {
      setProfile(null);
      return;
    }
    setLoading(true);
    setError(null);
    getCustomerProfile(customerId)
      .then(setProfile)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [customerId]);

  return { profile, loading, error };
}
