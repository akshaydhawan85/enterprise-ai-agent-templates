/* API client for communicating with the FastAPI backend. */

import axios from "axios";
import type {
  AuditLogList,
  CrewExecution,
  CrewKickoffRequest,
  CrewStatus,
  Project,
  ProjectList,
  Report,
  ReportList,
  Source,
  TokenResponse,
} from "./types";

const client = axios.create({ baseURL: "" });

// Attach JWT token to every request when available
client.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// --------------------------------------------------------------------------
// Auth
// --------------------------------------------------------------------------

export async function login(email: string, password: string): Promise<TokenResponse> {
  const { data } = await client.post<TokenResponse>("/auth/login", { email, password });
  localStorage.setItem("token", data.access_token);
  return data;
}

export async function register(
  email: string,
  password: string,
  full_name: string,
  role: string
): Promise<unknown> {
  const { data } = await client.post("/auth/register", { email, password, full_name, role });
  return data;
}

export function logout(): void {
  localStorage.removeItem("token");
}

export function isAuthenticated(): boolean {
  return Boolean(localStorage.getItem("token"));
}

// --------------------------------------------------------------------------
// Projects
// --------------------------------------------------------------------------

export async function listProjects(skip = 0, limit = 50): Promise<ProjectList> {
  const { data } = await client.get<ProjectList>("/api/projects", { params: { skip, limit } });
  return data;
}

export async function getProject(id: string): Promise<Project> {
  const { data } = await client.get<Project>(`/api/projects/${id}`);
  return data;
}

export async function createProject(body: {
  name: string;
  description?: string;
  industry: string;
  market: string;
  target_company?: string;
}): Promise<Project> {
  const { data } = await client.post<Project>("/api/projects", body);
  return data;
}

export async function updateProject(
  id: string,
  body: Partial<Pick<Project, "name" | "description" | "industry" | "market" | "target_company" | "status">>
): Promise<Project> {
  const { data } = await client.patch<Project>(`/api/projects/${id}`, body);
  return data;
}

export async function deleteProject(id: string): Promise<void> {
  await client.delete(`/api/projects/${id}`);
}

// --------------------------------------------------------------------------
// Crews
// --------------------------------------------------------------------------

export async function kickoffCrew(projectId: string, body: CrewKickoffRequest): Promise<CrewExecution> {
  const { data } = await client.post<CrewExecution>(`/api/projects/${projectId}/crews`, body);
  return data;
}

export async function listExecutions(projectId: string): Promise<CrewExecution[]> {
  const { data } = await client.get<CrewExecution[]>(`/api/projects/${projectId}/crews`);
  return data;
}

export async function getExecutionStatus(projectId: string, executionId: string): Promise<CrewStatus> {
  const { data } = await client.get<CrewStatus>(`/api/projects/${projectId}/crews/${executionId}`);
  return data;
}

export async function cancelExecution(projectId: string, executionId: string): Promise<CrewExecution> {
  const { data } = await client.post<CrewExecution>(`/api/projects/${projectId}/crews/${executionId}/cancel`);
  return data;
}

export async function getExecutionSources(projectId: string, executionId: string): Promise<Source[]> {
  const { data } = await client.get<Source[]>(`/api/projects/${projectId}/crews/${executionId}/sources`);
  return data;
}

// --------------------------------------------------------------------------
// Reports
// --------------------------------------------------------------------------

export async function listReports(projectId: string): Promise<ReportList> {
  const { data } = await client.get<ReportList>(`/api/projects/${projectId}/reports`);
  return data;
}

export async function getReport(projectId: string, reportId: string): Promise<Report> {
  const { data } = await client.get<Report>(`/api/projects/${projectId}/reports/${reportId}`);
  return data;
}

export async function generateReport(projectId: string, executionId: string, title?: string): Promise<Report> {
  const { data } = await client.post<Report>(`/api/projects/${projectId}/reports/generate/${executionId}`, null, {
    params: title ? { title } : undefined,
  });
  return data;
}

export async function getReportSources(projectId: string, reportId: string): Promise<Source[]> {
  const { data } = await client.get<Source[]>(`/api/projects/${projectId}/reports/${reportId}/sources`);
  return data;
}

// --------------------------------------------------------------------------
// Audit
// --------------------------------------------------------------------------

export async function listAuditLogs(params?: {
  resource_type?: string;
  resource_id?: string;
  user_id?: string;
  action?: string;
  limit?: number;
  offset?: number;
}): Promise<AuditLogList> {
  const { data } = await client.get<AuditLogList>("/api/audit", { params });
  return data;
}
