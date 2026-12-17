import axios from "axios";
import type {
  CapitalRatios,
  LCRResult,
  NSFRResult,
  ValidationSummary,
  FilingDeadline,
  StressTestResult,
  VarianceItem,
  StressScenario,
  ReportType,
} from "./types";

const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("auth_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Reports
export async function generateReport(
  reportType: ReportType,
  data: Record<string, unknown>,
  includeNarrative = false
): Promise<Record<string, unknown>> {
  const res = await api.post("/reports/generate", {
    report_type: reportType,
    reporting_period_end: new Date().toISOString(),
    institution_id: "00000000-0000-0000-0000-000000000000",
    include_narrative: includeNarrative,
    data_sources: data,
  });
  return res.data;
}

export async function calculateCapitalRatios(
  data: Record<string, number>
): Promise<{ capital_ratios: CapitalRatios }> {
  const res = await api.post("/reports/capital-ratios", data);
  return res.data;
}

export async function calculateLiquidity(
  data: Record<string, number>
): Promise<{ liquidity_metrics: { lcr: LCRResult; nsfr: NSFRResult } }> {
  const res = await api.post("/reports/liquidity-metrics", data);
  return res.data;
}

export async function runStressTest(
  capitalData: Record<string, unknown>,
  scenario: StressScenario = "severely_adverse",
  quarters = 9
): Promise<{ stress_test: StressTestResult }> {
  const res = await api.post("/reports/stress-test", {
    report_id: "00000000-0000-0000-0000-000000000000",
    scenario,
    projection_quarters: quarters,
    custom_parameters: capitalData,
  });
  return res.data;
}

// Validations
export async function runValidation(
  data: Record<string, unknown>,
  categories?: string[]
): Promise<{ validation: ValidationSummary }> {
  const res = await api.post("/validations/run", data, {
    params: { categories },
  });
  return res.data;
}

// Calendar
export async function getUpcomingDeadlines(
  daysAhead = 90,
  reportTypes?: string
): Promise<{ deadlines: FilingDeadline[]; total: number }> {
  const res = await api.get("/calendar/upcoming", {
    params: { days_ahead: daysAhead, report_types: reportTypes },
  });
  return res.data;
}

export async function getOverdueDeadlines(): Promise<{
  deadlines: FilingDeadline[];
  total: number;
}> {
  const res = await api.get("/calendar/overdue");
  return res.data;
}

// Filings
export async function listFilings(
  institutionId?: string,
  status?: string
): Promise<{ filings: Record<string, unknown>[]; count: number }> {
  const res = await api.get("/filings/", {
    params: { institution_id: institutionId, filing_status: status },
  });
  return res.data;
}

// Agent
export async function sendAgentMessage(
  message: string,
  conversationId?: string,
  context?: Record<string, unknown>
): Promise<{
  message: string;
  conversation_id: string;
  tool_calls: Array<{ tool: string; input: Record<string, unknown> }>;
  sources: string[];
}> {
  const res = await api.post("/agent/chat", {
    message,
    conversation_id: conversationId,
    context,
  });
  return res.data;
}

// Audit
export async function getAuditLog(
  params?: Record<string, string | number>
): Promise<{ entries: Record<string, unknown>[]; total: number }> {
  const res = await api.get("/audit/", { params });
  return res.data;
}

export default api;
