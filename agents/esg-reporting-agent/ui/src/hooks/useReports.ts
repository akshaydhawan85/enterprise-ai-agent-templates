import { useState, useEffect, useCallback } from "react";
import type { Report, FrameworkName } from "../types";
import { fetchReports, createReport, updateReport, generateReport, deleteReport } from "../api";

export function useReports(framework?: FrameworkName) {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReports(framework);
      setReports(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setLoading(false);
    }
  }, [framework]);

  useEffect(() => { load(); }, [load]);

  const addReport = async (body: { title: string; framework: string; reporting_year: number }) => {
    const created = await createReport(body);
    setReports(prev => [...prev, created]);
    return created;
  };

  const generate = async (reportId: string, body: Record<string, unknown>) => {
    const updated = await generateReport(reportId, body);
    setReports(prev => prev.map(r => r.id === reportId ? updated : r));
    return updated;
  };

  const update = async (id: string, body: Partial<Report>) => {
    const updated = await updateReport(id, body);
    setReports(prev => prev.map(r => r.id === id ? updated : r));
    return updated;
  };

  const remove = async (id: string) => {
    await deleteReport(id);
    setReports(prev => prev.filter(r => r.id !== id));
  };

  return { reports, loading, error, refresh: load, addReport, generate, update, remove };
}
