import { useState, useCallback, useEffect } from "react";
import { getUpcomingDeadlines, getOverdueDeadlines, listFilings } from "../api";
import type { FilingDeadline } from "../types";

interface UseFilingsReturn {
  loading: boolean;
  error: string | null;
  upcoming: FilingDeadline[];
  overdue: FilingDeadline[];
  filings: Record<string, unknown>[];
  refresh: () => Promise<void>;
}

export default function useFilings(): UseFilingsReturn {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [upcoming, setUpcoming] = useState<FilingDeadline[]>([]);
  const [overdue, setOverdue] = useState<FilingDeadline[]>([]);
  const [filings, setFilings] = useState<Record<string, unknown>[]>([]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [upRes, overRes, filRes] = await Promise.all([
        getUpcomingDeadlines(90),
        getOverdueDeadlines(),
        listFilings(),
      ]);
      setUpcoming(upRes.deadlines || []);
      setOverdue(overRes.deadlines || []);
      setFilings(filRes.filings || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load filings");
    } finally {
      setLoading(false);
    }
  }, []);

  return { loading, error, upcoming, overdue, filings, refresh };
}
