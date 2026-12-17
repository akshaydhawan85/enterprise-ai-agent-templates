import { useEffect, useState, useCallback } from "react";
import { fetchPrograms, fetchProgram, fetchProgramStats } from "../api";
import type { GrantProgram, ProgramStats } from "../types";

export function usePrograms(statusFilter?: string) {
  const [programs, setPrograms] = useState<GrantProgram[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchPrograms(statusFilter)
      .then((res) => setPrograms(res.data))
      .catch((err) => setError(err.response?.data?.detail ?? "Failed to load programs"))
      .finally(() => setLoading(false));
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  return { programs, loading, error, reload: load };
}

export function useProgram(id: string | undefined) {
  const [program, setProgram] = useState<GrantProgram | null>(null);
  const [stats, setStats] = useState<ProgramStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([fetchProgram(id), fetchProgramStats(id).catch(() => ({ data: null }))])
      .then(([pRes, sRes]) => {
        setProgram(pRes.data);
        setStats(sRes.data);
      })
      .finally(() => setLoading(false));
  }, [id]);

  return { program, stats, loading };
}
