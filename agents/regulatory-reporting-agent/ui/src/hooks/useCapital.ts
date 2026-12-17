import { useState, useCallback } from "react";
import { calculateCapitalRatios, calculateLiquidity, runStressTest } from "../api";
import type { CapitalRatios, LCRResult, NSFRResult, StressTestResult, StressScenario } from "../types";

interface UseCapitalReturn {
  loading: boolean;
  error: string | null;
  capitalRatios: CapitalRatios | null;
  lcr: LCRResult | null;
  nsfr: NSFRResult | null;
  stressTest: StressTestResult | null;
  calcCapital: (data: Record<string, number>) => Promise<void>;
  calcLiquidity: (data: Record<string, number>) => Promise<void>;
  runStress: (data: Record<string, unknown>, scenario?: StressScenario) => Promise<void>;
}

export default function useCapital(): UseCapitalReturn {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [capitalRatios, setCapitalRatios] = useState<CapitalRatios | null>(null);
  const [lcr, setLcr] = useState<LCRResult | null>(null);
  const [nsfr, setNsfr] = useState<NSFRResult | null>(null);
  const [stressTest, setStressTest] = useState<StressTestResult | null>(null);

  const calcCapital = useCallback(async (data: Record<string, number>) => {
    setLoading(true);
    setError(null);
    try {
      const result = await calculateCapitalRatios(data);
      setCapitalRatios(result.capital_ratios);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Capital calculation failed");
    } finally {
      setLoading(false);
    }
  }, []);

  const calcLiquidity = useCallback(async (data: Record<string, number>) => {
    setLoading(true);
    setError(null);
    try {
      const result = await calculateLiquidity(data);
      setLcr(result.liquidity_metrics.lcr);
      setNsfr(result.liquidity_metrics.nsfr);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Liquidity calculation failed");
    } finally {
      setLoading(false);
    }
  }, []);

  const runStress = useCallback(async (data: Record<string, unknown>, scenario: StressScenario = "severely_adverse") => {
    setLoading(true);
    setError(null);
    try {
      const result = await runStressTest(data, scenario);
      setStressTest(result.stress_test);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Stress test failed");
    } finally {
      setLoading(false);
    }
  }, []);

  return { loading, error, capitalRatios, lcr, nsfr, stressTest, calcCapital, calcLiquidity, runStress };
}
