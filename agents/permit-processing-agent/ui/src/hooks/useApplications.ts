import { useState, useEffect, useCallback } from "react";
import { getApplications, createApplication } from "../api";
import type { Application } from "../types";

export function useApplications() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  const fetch = useCallback(async (p = page) => {
    setLoading(true);
    try {
      const { data } = await getApplications(p);
      setApplications(data.items);
      setTotal(data.total);
    } catch {
      // API may not be available in dev
      setApplications([]);
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    fetch();
  }, [fetch]);

  const create = async (data: Partial<Application>) => {
    const { data: created } = await createApplication(data);
    setApplications((prev) => [created, ...prev]);
    return created;
  };

  return { applications, total, loading, page, setPage, create, refresh: fetch };
}
