import { useCallback, useState } from "react";
import { listCharts, createChart, analyzeChart, calculateCapability } from "../api";
import type { SPCChartConfig, SPCAnalysisResult, CapabilityResult } from "../types";

export function useSPC() {
  const [charts, setCharts] = useState<SPCChartConfig[]>([]);
  const [analysis, setAnalysis] = useState<SPCAnalysisResult | null>(null);
  const [capability, setCapability] = useState<CapabilityResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchCharts = useCallback(async (partNumber?: string) => {
    setLoading(true);
    try {
      const data = await listCharts(partNumber);
      setCharts(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const addChart = useCallback(async (data: any) => {
    const result = await createChart(data);
    setCharts((prev) => [...prev, result]);
    return result;
  }, []);

  const runAnalysis = useCallback(async (chartId: string) => {
    setLoading(true);
    try {
      const data = await analyzeChart(chartId);
      setAnalysis(data);
      return data;
    } catch (e: any) {
      setError(e.message);
      throw e;
    } finally {
      setLoading(false);
    }
  }, []);

  const runCapability = useCallback(async (measurements: number[], usl: number, lsl: number, target?: number) => {
    setLoading(true);
    try {
      const data = await calculateCapability({ measurements, usl, lsl, target });
      setCapability(data);
      return data;
    } catch (e: any) {
      setError(e.message);
      throw e;
    } finally {
      setLoading(false);
    }
  }, []);

  return { charts, analysis, capability, loading, error, fetchCharts, addChart, runAnalysis, runCapability };
}
