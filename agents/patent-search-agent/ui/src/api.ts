/** API client for Patent Search & Analysis Agent. */

import type {
  TokenResponse,
  PatentSearch,
  PatentResult,
  PatentAnalysis,
  LandscapeAnalysis,
  PatentMonitor,
  MonitorAlert,
  AuditEntry,
} from "./types";

const BASE = "/api";

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}`, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
}

async function request<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { ...opts, headers: { ...authHeaders(), ...(opts.headers as Record<string, string>) } });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || res.statusText);
  }
  if (res.status === 204) return undefined as unknown as T;
  return res.json();
}

// Auth
export const register = (data: { email: string; password: string; full_name: string; role?: string }) =>
  request<TokenResponse>("/auth/register", { method: "POST", body: JSON.stringify(data) });

export const login = (data: { email: string; password: string }) =>
  request<TokenResponse>("/auth/login", { method: "POST", body: JSON.stringify(data) });

export const getMe = () => request<TokenResponse["user"]>("/auth/me");

// Searches
export const createSearch = (data: Record<string, unknown>) =>
  request<PatentSearch>("/searches", { method: "POST", body: JSON.stringify(data) });

export const listSearches = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<{ searches: PatentSearch[]; total: number }>(`/searches${qs}`);
};

export const getSearch = (id: string) =>
  request<PatentSearch & { results: PatentResult[] }>(`/searches/${id}`);

export const deleteSearch = (id: string) =>
  request<void>(`/searches/${id}`, { method: "DELETE" });

export const cancelSearch = (id: string) =>
  request<PatentSearch>(`/searches/${id}/cancel`, { method: "POST" });

// Analyses
export const createAnalysis = (data: Record<string, unknown>) =>
  request<PatentAnalysis>("/analyses", { method: "POST", body: JSON.stringify(data) });

export const listAnalyses = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<{ analyses: PatentAnalysis[]; total: number }>(`/analyses${qs}`);
};

export const getAnalysis = (id: string) =>
  request<PatentAnalysis>(`/analyses/${id}`);

export const deleteAnalysis = (id: string) =>
  request<void>(`/analyses/${id}`, { method: "DELETE" });

// Landscapes
export const createLandscape = (data: Record<string, unknown>) =>
  request<LandscapeAnalysis>("/landscapes", { method: "POST", body: JSON.stringify(data) });

export const listLandscapes = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<{ landscapes: LandscapeAnalysis[]; total: number }>(`/landscapes${qs}`);
};

export const getLandscape = (id: string) =>
  request<LandscapeAnalysis>(`/landscapes/${id}`);

export const deleteLandscape = (id: string) =>
  request<void>(`/landscapes/${id}`, { method: "DELETE" });

// Monitors
export const createMonitor = (data: Record<string, unknown>) =>
  request<PatentMonitor>("/monitors", { method: "POST", body: JSON.stringify(data) });

export const listMonitors = () =>
  request<PatentMonitor[]>("/monitors");

export const getMonitor = (id: string) =>
  request<PatentMonitor & { alerts: MonitorAlert[] }>(`/monitors/${id}`);

export const toggleMonitor = (id: string) =>
  request<PatentMonitor>(`/monitors/${id}/toggle`, { method: "PUT" });

export const deleteMonitor = (id: string) =>
  request<void>(`/monitors/${id}`, { method: "DELETE" });

export const getAlerts = (monitorId: string, unreadOnly = false) =>
  request<MonitorAlert[]>(`/monitors/${monitorId}/alerts?unread_only=${unreadOnly}`);

export const markAlertRead = (alertId: string) =>
  request<MonitorAlert>(`/monitors/alerts/${alertId}/read`, { method: "PUT" });

// Audit
export const listAuditEntries = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<{ entries: AuditEntry[]; total: number }>(`/audit${qs}`);
};

export const listMyAuditEntries = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<{ entries: AuditEntry[]; total: number }>(`/audit/my${qs}`);
};
