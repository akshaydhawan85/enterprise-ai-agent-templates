import { useState, useCallback } from "react";
import { runDispatch, fetchDispatchPlans } from "../api";
import type { DispatchPlan } from "../types";

export function useDispatch() {
  const [plans, setPlans] = useState<DispatchPlan[]>([]);
  const [currentPlan, setCurrentPlan] = useState<DispatchPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPlans = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchDispatchPlans();
      setPlans(data);
      setError(null);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  const optimize = useCallback(async (totalLoadMw: number, reserveMarginPct: number) => {
    setLoading(true);
    setError(null);
    try {
      const plan = await runDispatch({
        period_start: new Date().toISOString(),
        period_end: new Date(Date.now() + 3600000).toISOString(),
        total_load_mw: totalLoadMw,
        reserve_margin_pct: reserveMarginPct,
      });
      setCurrentPlan(plan);
      return plan;
    } catch (e) {
      setError(String(e));
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  return { plans, currentPlan, loading, error, loadPlans, optimize };
}
