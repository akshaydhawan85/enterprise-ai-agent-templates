/** API client for the ESG Reporting Agent backend. */

import axios from "axios";
import type {
  ESGMetric,
  DataPoint,
  Report,
  Target,
  TargetProgress,
  FrameworkCoverage,
  ESGScore,
  AuditEntry,
  AgentMessage,
} from "./types";

const api = axios.create({ baseURL: "/api/v1" });

// Intercept to add auth token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("esg_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------
export async function login(email: string, password: string) {
  const { data } = await api.post("/auth/login", { email, password });
  localStorage.setItem("esg_token", data.access_token);
  return data;
}

export function logout() {
  localStorage.removeItem("esg_token");
}

// ---------------------------------------------------------------------------
// Metrics
// ---------------------------------------------------------------------------
export async function fetchMetrics(category?: string): Promise<ESGMetric[]> {
  const params = category ? { category } : {};
  const { data } = await api.get("/metrics", { params });
  return data;
}

export async function createMetric(body: Partial<ESGMetric>): Promise<ESGMetric> {
  const { data } = await api.post("/metrics", body);
  return data;
}

export async function deleteMetric(id: string): Promise<void> {
  await api.delete(`/metrics/${id}`);
}

export async function createDataPoint(body: Partial<DataPoint>): Promise<DataPoint> {
  const { data } = await api.post("/metrics/data-points", body);
  return data;
}

export async function fetchDataPointsByYear(year: number): Promise<DataPoint[]> {
  const { data } = await api.get("/metrics/data-points/by-year", { params: { reporting_year: year } });
  return data;
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------
export async function fetchReports(framework?: string): Promise<Report[]> {
  const params = framework ? { framework } : {};
  const { data } = await api.get("/reports", { params });
  return data;
}

export async function createReport(body: { title: string; framework: string; reporting_year: number }): Promise<Report> {
  const { data } = await api.post("/reports", body);
  return data;
}

export async function generateReport(reportId: string, body: Record<string, unknown>): Promise<Report> {
  const { data } = await api.post(`/reports/${reportId}/generate`, body);
  return data;
}

export async function updateReport(id: string, body: Partial<Report>): Promise<Report> {
  const { data } = await api.patch(`/reports/${id}`, body);
  return data;
}

export async function deleteReport(id: string): Promise<void> {
  await api.delete(`/reports/${id}`);
}

// ---------------------------------------------------------------------------
// Frameworks
// ---------------------------------------------------------------------------
export async function fetchFrameworks() {
  const { data } = await api.get("/frameworks");
  return data.frameworks;
}

export async function fetchFrameworkMapping(framework: string, metrics: string[], industry?: string): Promise<FrameworkCoverage> {
  const { data } = await api.get(`/frameworks/${framework}/mapping`, {
    params: { metrics: metrics.join(","), industry },
  });
  return data;
}

export async function fetchFrameworkGaps(framework: string, metrics: string[], industry?: string) {
  const { data } = await api.get(`/frameworks/${framework}/gaps`, {
    params: { metrics: metrics.join(","), industry },
  });
  return data;
}

export async function fetchAllAlignment(metrics: string[], industry?: string) {
  const { data } = await api.get("/frameworks/alignment/all", {
    params: { metrics: metrics.join(","), industry },
  });
  return data.frameworks;
}

export async function fetchReadiness(metrics: string[], industry?: string) {
  const { data } = await api.get("/frameworks/readiness", {
    params: { metrics: metrics.join(","), industry },
  });
  return data;
}

// ---------------------------------------------------------------------------
// Targets
// ---------------------------------------------------------------------------
export async function fetchTargets(category?: string): Promise<Target[]> {
  const params = category ? { category } : {};
  const { data } = await api.get("/targets", { params });
  return data;
}

export async function createTarget(body: Partial<Target>): Promise<Target> {
  const { data } = await api.post("/targets", body);
  return data;
}

export async function updateTarget(id: string, body: Partial<Target>): Promise<Target> {
  const { data } = await api.patch(`/targets/${id}`, body);
  return data;
}

export async function fetchTargetProgress(id: string): Promise<TargetProgress> {
  const { data } = await api.get(`/targets/${id}/progress`);
  return data;
}

export async function validateSBTi(id: string) {
  const { data } = await api.post(`/targets/${id}/validate-sbti`);
  return data;
}

// ---------------------------------------------------------------------------
// Audit
// ---------------------------------------------------------------------------
export async function fetchAuditLog(params?: Record<string, unknown>): Promise<AuditEntry[]> {
  const { data } = await api.get("/audit", { params });
  return data;
}

// ---------------------------------------------------------------------------
// Agent
// ---------------------------------------------------------------------------
export async function sendAgentMessage(
  message: string,
  conversationId?: string,
  context?: Record<string, unknown>
) {
  const { data } = await api.post("/agent/chat", {
    message,
    conversation_id: conversationId,
    context,
  });
  return data;
}

export default api;
