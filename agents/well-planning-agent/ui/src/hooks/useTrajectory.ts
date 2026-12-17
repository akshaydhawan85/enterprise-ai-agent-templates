import { useState, useCallback } from "react";
import { trajectoryApi } from "../api";
import type { Trajectory } from "../types";

export function useTrajectory() {
  const [trajectory, setTrajectory] = useState<Trajectory | null>(null);
  const [trajectories, setTrajectories] = useState<Trajectory[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchActiveTrajectory = useCallback(async (wellId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await trajectoryApi.getActive(wellId);
      setTrajectory(data);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Failed to load trajectory";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchAllTrajectories = useCallback(async (wellId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await trajectoryApi.list(wellId);
      setTrajectories(data);
      const active = data.find((t) => t.is_active);
      if (active) setTrajectory(active);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Failed to load trajectories";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  return { trajectory, trajectories, loading, error, fetchActiveTrajectory, fetchAllTrajectories };
}
