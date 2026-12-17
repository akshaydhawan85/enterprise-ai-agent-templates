import { useState, useEffect, useCallback } from "react";
import * as api from "../api";
import type { Report } from "../types";

export function useReports(projectId: string) {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError("");
    try {
      const data = await api.listReports(projectId);
      setReports(data.items);
    } catch (err) {
      setError("Failed to load reports");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    load();
  }, [load]);

  return { reports, loading, error, refresh: load };
}
