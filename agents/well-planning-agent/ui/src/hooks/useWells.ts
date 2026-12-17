import { useState, useCallback } from "react";
import { wellsApi } from "../api";
import type { Well } from "../types";

export function useWells() {
  const [wells, setWells] = useState<Well[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchWells = useCallback(
    async (params?: Record<string, string | number | undefined>) => {
      setLoading(true);
      setError(null);
      try {
        const cleanParams: Record<string, string | number> = {};
        if (params) {
          Object.entries(params).forEach(([k, v]) => {
            if (v !== undefined && v !== "") cleanParams[k] = v;
          });
        }
        const data = await wellsApi.list(cleanParams);
        setWells(data.wells);
        setTotal(data.total);
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : "Failed to load wells";
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { wells, total, loading, error, fetchWells };
}
