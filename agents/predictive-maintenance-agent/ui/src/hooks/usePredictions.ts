import { useEffect, useState, useCallback } from "react";
import type { Prediction, Anomaly } from "../types";
import { getPredictions, runPrediction, getAnomalies } from "../api";

export function usePredictions(assetId: string | null) {
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    if (!assetId) return;
    setLoading(true);
    getPredictions(assetId)
      .then(setPredictions)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [assetId]);

  useEffect(refresh, [refresh]);

  const run = useCallback(async () => {
    if (!assetId) return null;
    try {
      const p = await runPrediction(assetId);
      setPredictions((prev) => [p, ...prev]);
      return p;
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Prediction failed");
      return null;
    }
  }, [assetId]);

  return { predictions, loading, error, refresh, run, latest: predictions[0] ?? null };
}

export function useAnomalies(assetId: string | null) {
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!assetId) return;
    setLoading(true);
    getAnomalies(assetId)
      .then(setAnomalies)
      .finally(() => setLoading(false));
  }, [assetId]);

  return { anomalies, loading };
}
