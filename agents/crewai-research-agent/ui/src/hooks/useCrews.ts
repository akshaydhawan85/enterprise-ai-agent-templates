import { useState, useEffect, useCallback } from "react";
import * as api from "../api";
import type { CrewExecution } from "../types";

export function useCrews(projectId: string) {
  const [executions, setExecutions] = useState<CrewExecution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError("");
    try {
      const data = await api.listExecutions(projectId);
      setExecutions(data);
    } catch (err) {
      setError("Failed to load crew executions");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    load();
  }, [load]);

  return { executions, loading, error, refresh: load };
}
