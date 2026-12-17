import { useEffect, useState, useCallback } from "react";
import { fetchApplications, fetchApplication } from "../api";
import type { Application } from "../types";

export function useApplications(params?: { program_id?: string; status?: string }) {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchApplications(params)
      .then((res) => setApplications(res.data))
      .catch((err) => setError(err.response?.data?.detail ?? "Failed to load applications"))
      .finally(() => setLoading(false));
  }, [params?.program_id, params?.status]);

  useEffect(() => {
    load();
  }, [load]);

  return { applications, loading, error, reload: load };
}

export function useApplication(id: string | undefined) {
  const [application, setApplication] = useState<Application | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!id) return;
    setLoading(true);
    fetchApplication(id)
      .then((res) => setApplication(res.data))
      .catch((err) => setError(err.response?.data?.detail ?? "Failed to load application"))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  return { application, loading, error, reload: load };
}
