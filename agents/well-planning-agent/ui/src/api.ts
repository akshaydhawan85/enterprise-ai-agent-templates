/** API client for the Well Planning Agent backend. */

import axios from "axios";
import type {
  AgentChatResponse,
  CasingDesign,
  CostEstimate,
  MudProgram,
  RiskAssessment,
  TokenResponse,
  Trajectory,
  Well,
  WellListResponse,
} from "./types";

const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle 401 by redirecting to login
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

// ---------- Auth ----------

export const authApi = {
  login: (email: string, password: string) =>
    api.post<TokenResponse>("/auth/login", { email, password }).then((r) => r.data),
  register: (email: string, password: string, full_name: string, role: string) =>
    api.post<TokenResponse>("/auth/register", { email, password, full_name, role }).then((r) => r.data),
  me: () => api.get<TokenResponse["user"]>("/auth/me").then((r) => r.data),
};

// ---------- Wells ----------

export const wellsApi = {
  list: (params?: Record<string, string | number>) =>
    api.get<WellListResponse>("/wells", { params }).then((r) => r.data),
  get: (id: string) => api.get<Well>(`/wells/${id}`).then((r) => r.data),
  create: (data: Partial<Well>) => api.post<Well>("/wells", data).then((r) => r.data),
  update: (id: string, data: Partial<Well>) =>
    api.patch<Well>(`/wells/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/wells/${id}`),
};

// ---------- Trajectory ----------

export const trajectoryApi = {
  list: (wellId: string) =>
    api.get<Trajectory[]>(`/wells/${wellId}/trajectories`).then((r) => r.data),
  getActive: (wellId: string) =>
    api.get<Trajectory>(`/wells/${wellId}/trajectories/active`).then((r) => r.data),
  create: (wellId: string, data: Record<string, number>) =>
    api.post<Trajectory>(`/wells/${wellId}/trajectories`, data).then((r) => r.data),
};

// ---------- Engineering ----------

export const engineeringApi = {
  listCasing: (wellId: string) =>
    api.get<CasingDesign[]>(`/wells/${wellId}/engineering/casing`).then((r) => r.data),
  createCasing: (wellId: string, data: Record<string, unknown>) =>
    api.post<CasingDesign>(`/wells/${wellId}/engineering/casing`, data).then((r) => r.data),
  listMud: (wellId: string) =>
    api.get<MudProgram[]>(`/wells/${wellId}/engineering/mud`).then((r) => r.data),
  createMud: (wellId: string, data: Record<string, unknown>) =>
    api.post<MudProgram>(`/wells/${wellId}/engineering/mud`, data).then((r) => r.data),
};

// ---------- Costs ----------

export const costsApi = {
  list: (wellId: string) =>
    api.get<CostEstimate[]>(`/wells/${wellId}/costs`).then((r) => r.data),
  get: (wellId: string, costId: string) =>
    api.get<CostEstimate>(`/wells/${wellId}/costs/${costId}`).then((r) => r.data),
  create: (wellId: string, data: Record<string, number>) =>
    api.post<CostEstimate>(`/wells/${wellId}/costs`, data).then((r) => r.data),
};

// ---------- Risks ----------

export const risksApi = {
  list: (wellId: string) =>
    api.get<RiskAssessment[]>(`/wells/${wellId}/risks`).then((r) => r.data),
  create: (wellId: string, data: Record<string, unknown>) =>
    api.post<RiskAssessment>(`/wells/${wellId}/risks`, data).then((r) => r.data),
};

// ---------- Agent Chat ----------

export const agentApi = {
  chat: (message: string, wellId?: string) =>
    api
      .post<AgentChatResponse>(wellId ? `/wells/${wellId}/chat` : "/chat", {
        message,
        well_id: wellId,
      })
      .then((r) => r.data),
};

// ---------- Audit ----------

export const auditApi = {
  list: (params?: Record<string, string | number>) =>
    api.get("/audit", { params }).then((r) => r.data),
  entityTrail: (entityType: string, entityId: string) =>
    api.get(`/audit/entity/${entityType}/${entityId}`).then((r) => r.data),
};

export default api;
