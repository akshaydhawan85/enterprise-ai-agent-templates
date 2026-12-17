import { useState, useCallback } from "react";
import { generateForecast, getForecastPoints, decomposeDemand } from "../api";
import type { ForecastResponse, ForecastPoint, DecompositionResponse } from "../types";

export function useGenerateForecast() {
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generate = useCallback(
    async (params: { product_id: string; horizon?: number; method?: string; confidence_level?: number }) => {
      setLoading(true);
      setError(null);
      try {
        const data = await generateForecast(params);
        setForecast(data);
        return data;
      } catch (err: any) {
        setError(err.message);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  return { forecast, loading, error, generate };
}

export function useForecastPoints(productId: string | undefined) {
  const [points, setPoints] = useState<ForecastPoint[]>([]);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!productId) return;
    setLoading(true);
    try {
      const data = await getForecastPoints(productId);
      setPoints(data);
    } catch {
      setPoints([]);
    } finally {
      setLoading(false);
    }
  }, [productId]);

  return { points, loading, refresh };
}

export function useDecomposition() {
  const [data, setData] = useState<DecompositionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(
    async (params: { product_id: string; model_type?: string }) => {
      setLoading(true);
      setError(null);
      try {
        const result = await decomposeDemand(params);
        setData(result);
        return result;
      } catch (err: any) {
        setError(err.message);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  return { data, loading, error, run };
}
