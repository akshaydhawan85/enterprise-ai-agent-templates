import axios from "axios";
import type { Application, Review, Inspection, FeeBreakdown, FeeEstimate, AuditEntry, TokenResponse } from "./types";

const api = axios.create({ baseURL: "/api" });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

// Auth
export const login = (email: string, password: string) =>
  api.post<TokenResponse>("/auth/login", { email, password });

export const register = (data: { email: string; password: string; full_name: string; role: string }) =>
  api.post("/auth/register", data);

// Applications
export const getApplications = (page = 1, pageSize = 20, status?: string) =>
  api.get<{ items: Application[]; total: number; page: number; page_size: number }>(
    "/applications",
    { params: { page, page_size: pageSize, status_filter: status } }
  );

export const getApplication = (id: string) =>
  api.get<Application>(`/applications/${id}`);

export const createApplication = (data: Partial<Application>) =>
  api.post<Application>("/applications", data);

export const updateApplication = (id: string, data: Partial<Application>) =>
  api.patch<Application>(`/applications/${id}`, data);

export const analyzeApplication = (id: string) =>
  api.post<{ response: string; tool_calls: unknown[]; analysis: unknown }>(`/applications/${id}/analyze`);

// Reviews
export const getReviews = (applicationId?: string) =>
  api.get<Review[]>("/reviews", { params: { application_id: applicationId } });

export const createReview = (data: { application_id: string; discipline: string }) =>
  api.post<Review>("/reviews", data);

export const updateReview = (id: string, data: Partial<Review>) =>
  api.patch<Review>(`/reviews/${id}`, data);

// Inspections
export const getInspections = (applicationId?: string) =>
  api.get<Inspection[]>("/inspections", { params: { application_id: applicationId } });

export const createInspection = (data: Partial<Inspection>) =>
  api.post<Inspection>("/inspections", data);

export const updateInspection = (id: string, data: Partial<Inspection>) =>
  api.patch<Inspection>(`/inspections/${id}`, data);

// Fees
export const estimateFees = (data: { permit_type: string; project_valuation: number; is_government?: boolean; is_affordable_housing?: boolean; is_solar?: boolean }) =>
  api.post<FeeEstimate>("/fees/estimate", data);

export const calculateFees = (applicationId: string) =>
  api.post<FeeBreakdown>(`/fees/${applicationId}/calculate`);

export const getFees = (applicationId: string) =>
  api.get<FeeBreakdown[]>(`/fees/${applicationId}`);

export const recordPayment = (feeId: string) =>
  api.post<FeeBreakdown>(`/fees/${feeId}/pay`);

// Audit
export const getAuditLogs = (params?: { entity_type?: string; entity_id?: string; page?: number }) =>
  api.get<{ items: AuditEntry[]; total: number }>("/audit", { params });

export const getRecentAudit = (limit = 100) =>
  api.get<AuditEntry[]>("/audit/recent", { params: { limit } });

export default api;
