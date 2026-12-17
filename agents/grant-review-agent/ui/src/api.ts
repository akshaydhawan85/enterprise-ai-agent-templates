/* API client for the Grant Review Agent backend. */

import axios from "axios";
import type {
  Application,
  AuditLogEntry,
  ComplianceCheck,
  ConflictDeclaration,
  GrantProgram,
  ProgramStats,
  Review,
  RankingEntry,
} from "./types";

const client = axios.create({ baseURL: "/api" });

// Attach JWT token to every request
client.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auth
export const login = (email: string, password: string) =>
  client.post<{ access_token: string; role: string; user_id: string }>("/auth/login", { email, password });

// Programs
export const fetchPrograms = (status?: string) =>
  client.get<GrantProgram[]>("/programs", { params: { status } });

export const fetchProgram = (id: string) =>
  client.get<GrantProgram>(`/programs/${id}`);

export const createProgram = (data: Partial<GrantProgram>) =>
  client.post<GrantProgram>("/programs", data);

export const updateProgram = (id: string, data: Partial<GrantProgram>) =>
  client.patch<GrantProgram>(`/programs/${id}`, data);

export const fetchProgramStats = (id: string) =>
  client.get<ProgramStats>(`/programs/${id}/stats`);

// Applications
export const fetchApplications = (params?: { program_id?: string; status?: string }) =>
  client.get<Application[]>("/applications", { params });

export const fetchApplication = (id: string) =>
  client.get<Application>(`/applications/${id}`);

export const createApplication = (data: Partial<Application>) =>
  client.post<Application>("/applications", data);

export const updateApplication = (id: string, data: Partial<Application>) =>
  client.patch<Application>(`/applications/${id}`, data);

export const addBudgetItems = (applicationId: string, items: unknown[]) =>
  client.post(`/applications/${applicationId}/budget`, items);

export const runEligibilityCheck = (applicationId: string) =>
  client.post<{ overall_result: string; summary: string }>(`/applications/${applicationId}/check-eligibility`);

// Reviews
export const fetchReviews = (params?: { application_id?: string; reviewer_id?: string }) =>
  client.get<Review[]>("/reviews", { params });

export const assignReviewer = (data: { application_id: string; reviewer_id: string; is_primary?: boolean }) =>
  client.post<Review>("/reviews", data);

export const submitScores = (
  reviewId: string,
  data: { scores: { criterion: string; raw_score: number; comments?: string }[]; overall_comments: string; recommendation: string; strengths: string; weaknesses: string }
) => client.post<Review>(`/reviews/${reviewId}/scores`, data);

export const fetchConsensus = (applicationId: string) =>
  client.get(`/reviews/application/${applicationId}/consensus`);

// Compliance
export const runComplianceCheck = (applicationId: string, data: Record<string, unknown>) =>
  client.post(`/compliance/${applicationId}/check`, data);

export const fetchComplianceChecks = (applicationId: string) =>
  client.get<ComplianceCheck[]>(`/compliance/${applicationId}/checks`);

export const declareConflict = (data: { application_id: string; conflict_type: string; description: string; severity: string }) =>
  client.post<ConflictDeclaration>("/compliance/conflicts", data);

export const fetchConflicts = (params?: { application_id?: string; reviewer_id?: string }) =>
  client.get<ConflictDeclaration[]>("/compliance/conflicts", { params });

export const clearConflict = (conflictId: string) =>
  client.patch<ConflictDeclaration>(`/compliance/conflicts/${conflictId}/clear`);

export const runNarrativeAssessment = (applicationId: string) =>
  client.post(`/compliance/${applicationId}/narrative`);

// Audit
export const fetchAuditLogs = (params?: { resource_type?: string; resource_id?: string; limit?: number }) =>
  client.get<AuditLogEntry[]>("/audit", { params });

export const fetchResourceHistory = (resourceType: string, resourceId: string) =>
  client.get<AuditLogEntry[]>(`/audit/resource/${resourceType}/${resourceId}`);

// Agent
export const chatWithAgent = (message: string, context?: Record<string, unknown>) =>
  client.post<{ response: string; tool_calls: unknown[]; metadata: Record<string, unknown> }>("/agent/chat", { message, context });
