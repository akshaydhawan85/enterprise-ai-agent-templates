import { useState, useCallback } from "react";
import { generateReport, runValidation } from "../api";
import type { ReportType, ValidationSummary } from "../types";

interface UseReportsReturn {
  loading: boolean;
  error: string | null;
  report: Record<string, unknown> | null;
  validation: ValidationSummary | null;
  generate: (reportType: ReportType, data: Record<string, unknown>) => Promise<void>;
  validate: (data: Record<string, unknown>, categories?: string[]) => Promise<void>;
}

export default function useReports(): UseReportsReturn {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [validation, setValidation] = useState<ValidationSummary | null>(null);

  const generate = useCallback(async (reportType: ReportType, data: Record<string, unknown>) => {
    setLoading(true);
    setError(null);
    try {
      const result = await generateReport(reportType, data, true);
      setReport(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report");
    } finally {
      setLoading(false);
    }
  }, []);

  const validate = useCallback(async (data: Record<string, unknown>, categories?: string[]) => {
    setLoading(true);
    setError(null);
    try {
      const result = await runValidation(data, categories);
      setValidation(result.validation);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation failed");
    } finally {
      setLoading(false);
    }
  }, []);

  return { loading, error, report, validation, generate, validate };
}
