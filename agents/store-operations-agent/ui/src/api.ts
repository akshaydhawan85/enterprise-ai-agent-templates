/** API client for the Store Operations backend. */

import type {
  AuthToken,
  AuditLogEntry,
  Employee,
  GenerateScheduleResult,
  InventoryAuditResult,
  PerformanceMetric,
  Schedule,
  Scorecard,
  ShrinkageAnalysis,
  ShrinkageEvent,
  Store,
  Task,
  TrafficForecast,
} from "./types";

const BASE_URL = "/api";

function getHeaders(): Record<string, string> {
  const token = localStorage.getItem("access_token");
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: { ...getHeaders(), ...((options.headers as Record<string, string>) || {}) },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || `HTTP ${response.status}`);
  }
  return response.json();
}

// --- Auth ---

export async function login(email: string, password: string): Promise<AuthToken> {
  const result = await request<AuthToken>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem("access_token", result.access_token);
  localStorage.setItem("role", result.role);
  localStorage.setItem("store_id", result.store_id || "");
  localStorage.setItem("employee_id", result.employee_id);
  return result;
}

export function logout(): void {
  localStorage.removeItem("access_token");
  localStorage.removeItem("role");
  localStorage.removeItem("store_id");
  localStorage.removeItem("employee_id");
}

export function isAuthenticated(): boolean {
  return !!localStorage.getItem("access_token");
}

// --- Stores ---

export async function fetchStores(filters?: { district?: string; region?: string }): Promise<Store[]> {
  const params = new URLSearchParams();
  if (filters?.district) params.set("district", filters.district);
  if (filters?.region) params.set("region", filters.region);
  const qs = params.toString();
  return request<Store[]>(`/stores${qs ? `?${qs}` : ""}`);
}

export async function fetchStore(storeId: string): Promise<Store> {
  return request<Store>(`/stores/${storeId}`);
}

export async function fetchEmployees(storeId: string): Promise<Employee[]> {
  return request<Employee[]>(`/stores/${storeId}/employees`);
}

// --- Scheduling ---

export async function fetchSchedules(storeId: string, weekStart?: string): Promise<Schedule[]> {
  const params = weekStart ? `?week_start=${weekStart}` : "";
  return request<Schedule[]>(`/scheduling/${storeId}/schedules${params}`);
}

export async function generateSchedule(
  storeId: string,
  weekStart: string,
  laborBudgetOverride?: number
): Promise<GenerateScheduleResult> {
  return request<GenerateScheduleResult>(`/scheduling/${storeId}/generate`, {
    method: "POST",
    body: JSON.stringify({
      store_id: storeId,
      week_start: weekStart,
      labor_budget_override: laborBudgetOverride,
    }),
  });
}

export async function publishSchedules(storeId: string, weekStart: string): Promise<{ published: number }> {
  return request<{ published: number }>(`/scheduling/${storeId}/schedules/publish?week_start=${weekStart}`, {
    method: "POST",
  });
}

// --- Inventory ---

export async function runInventoryAudit(
  storeId: string,
  options?: { department?: string; dateFrom?: string; dateTo?: string }
): Promise<InventoryAuditResult> {
  return request<InventoryAuditResult>(`/inventory/${storeId}/audit`, {
    method: "POST",
    body: JSON.stringify({
      store_id: storeId,
      department: options?.department,
      date_from: options?.dateFrom,
      date_to: options?.dateTo,
    }),
  });
}

export async function fetchShrinkageEvents(storeId: string): Promise<ShrinkageEvent[]> {
  return request<ShrinkageEvent[]>(`/inventory/${storeId}/shrinkage`);
}

export async function analyzeShrinkage(
  storeId: string,
  options?: { dateFrom?: string; dateTo?: string }
): Promise<ShrinkageAnalysis> {
  return request<ShrinkageAnalysis>(`/inventory/${storeId}/shrinkage/analysis`, {
    method: "POST",
    body: JSON.stringify({
      store_id: storeId,
      date_from: options?.dateFrom,
      date_to: options?.dateTo,
    }),
  });
}

// --- Performance ---

export async function fetchPerformanceMetrics(
  storeId: string,
  dateFrom?: string,
  dateTo?: string
): Promise<PerformanceMetric[]> {
  const params = new URLSearchParams();
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  const qs = params.toString();
  return request<PerformanceMetric[]>(`/performance/${storeId}/metrics${qs ? `?${qs}` : ""}`);
}

export async function fetchScorecard(storeId: string, includePeers = true): Promise<Scorecard> {
  return request<Scorecard>(`/performance/${storeId}/scorecard`, {
    method: "POST",
    body: JSON.stringify({ store_id: storeId, include_peer_comparison: includePeers }),
  });
}

// --- Tasks ---

export async function fetchTasks(storeId: string, status?: string): Promise<Task[]> {
  const params = status ? `?status=${status}` : "";
  return request<Task[]>(`/tasks/${storeId}${params}`);
}

export async function updateTask(storeId: string, taskId: string, updates: Partial<Task>): Promise<Task> {
  return request<Task>(`/tasks/${storeId}/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify(updates),
  });
}

export async function generateDailyTasks(storeId: string): Promise<{ tasks_generated: number }> {
  return request<{ tasks_generated: number }>(`/tasks/${storeId}/generate`, { method: "POST" });
}

// --- Traffic ---

export async function forecastTraffic(storeId: string, forecastDate: string): Promise<TrafficForecast> {
  return request<TrafficForecast>(`/traffic/${storeId}/forecast`, {
    method: "POST",
    body: JSON.stringify({ store_id: storeId, forecast_date: forecastDate, include_staffing_overlay: true }),
  });
}

// --- Agent ---

export async function chatWithAgent(
  message: string,
  storeId?: string,
  conversationId?: string
): Promise<{ reply: string; tool_calls: Array<{ tool: string; success: boolean }>; conversation_id: string }> {
  return request("/agent/chat", {
    method: "POST",
    body: JSON.stringify({ message, store_id: storeId, conversation_id: conversationId }),
  });
}

// --- Audit ---

export async function fetchAuditLogs(storeId: string): Promise<AuditLogEntry[]> {
  return request<AuditLogEntry[]>(`/audit/${storeId}/logs`);
}
