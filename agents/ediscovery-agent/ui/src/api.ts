/** API client for the eDiscovery backend. */

import axios from "axios";
import type { Matter, Document, SearchRequest, SearchResponse, Production, ReviewDecision, TARMetrics, AuditEntry, PrivilegeLogEntry, Custodian } from "./types";

const api = axios.create({ baseURL: "/api" });

// Attach token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Auth
export const login = (username: string, password: string) =>
  api.post<{ access_token: string; role: string }>("/auth/token", { username, password });

// Matters
export const listMatters = () => api.get<Matter[]>("/matters");
export const getMatter = (id: string) => api.get<Matter>(`/matters/${id}`);
export const createMatter = (data: Partial<Matter>) => api.post<Matter>("/matters", data);
export const updateMatter = (id: string, data: Partial<Matter>) => api.patch<Matter>(`/matters/${id}`, data);

// Custodians
export const listCustodians = (matterId: string) => api.get<Custodian[]>(`/matters/${matterId}/custodians`);
export const addCustodian = (matterId: string, data: Partial<Custodian>) => api.post<Custodian>(`/matters/${matterId}/custodians`, data);

// Documents
export const searchDocuments = (matterId: string, params: SearchRequest) =>
  api.post<SearchResponse>(`/matters/${matterId}/documents/search`, params);
export const getDocument = (matterId: string, docId: string) =>
  api.get<Document>(`/matters/${matterId}/documents/${docId}`);
export const getDocumentText = (matterId: string, docId: string) =>
  api.get<{ text: string }>(`/matters/${matterId}/documents/${docId}/text`);
export const getDocumentFamily = (matterId: string, docId: string) =>
  api.get<Document[]>(`/matters/${matterId}/documents/${docId}/family`);
export const uploadDocument = (matterId: string, file: File, custodianId?: string) => {
  const formData = new FormData();
  formData.append("file", file);
  const params = custodianId ? `?custodian_id=${custodianId}` : "";
  return api.post<Document>(`/matters/${matterId}/documents${params}`, formData);
};
export const batchCode = (matterId: string, data: { document_ids: string[]; decision_type: string; code: string; issues?: string[] }) =>
  api.post(`/matters/${matterId}/documents/batch-code`, data);

// Review
export const getReviewQueue = (matterId: string, batchSize = 50, method = "tar") =>
  api.get(`/matters/${matterId}/review/queue`, { params: { batch_size: batchSize, method } });
export const createDecision = (matterId: string, docId: string, data: Partial<ReviewDecision>) =>
  api.post<ReviewDecision>(`/matters/${matterId}/review/${docId}/decisions`, data);
export const getDecisions = (matterId: string, docId: string) =>
  api.get<ReviewDecision[]>(`/matters/${matterId}/review/${docId}/decisions`);

// TAR
export const initTAR = (matterId: string, data: { recall_target: number; method: string }) =>
  api.post(`/matters/${matterId}/review/tar/init`, data);
export const getNextTARBatch = (matterId: string) =>
  api.post(`/matters/${matterId}/review/tar/next-batch`);
export const getTARMetrics = (matterId: string) =>
  api.get<TARMetrics>(`/matters/${matterId}/review/tar/metrics`);
export const runElusionTest = (matterId: string, sampleSize: number) =>
  api.post(`/matters/${matterId}/review/tar/elusion-test`, { sample_size: sampleSize });

// Productions
export const listProductions = (matterId: string) =>
  api.get<Production[]>(`/matters/${matterId}/productions`);
export const createProduction = (matterId: string, data: Partial<Production>) =>
  api.post<Production>(`/matters/${matterId}/productions`, data);
export const addDocsToProduction = (matterId: string, prodId: string, docIds: string[]) =>
  api.post(`/matters/${matterId}/productions/${prodId}/documents`, { document_ids: docIds });
export const finalizeProduction = (matterId: string, prodId: string) =>
  api.post<Production>(`/matters/${matterId}/productions/${prodId}/finalize`);
export const getLoadFile = (matterId: string, prodId: string) =>
  api.get(`/matters/${matterId}/productions/${prodId}/load-file`);

// Privilege Log
export const getPrivilegeLog = (matterId: string) =>
  api.get<PrivilegeLogEntry[]>(`/matters/${matterId}/productions/privilege-log`);

// Audit
export const getAuditTrail = (matterId: string, limit = 100) =>
  api.get<AuditEntry[]>(`/matters/${matterId}/audit`, { params: { limit } });
export const verifyAuditChain = (matterId: string) =>
  api.get(`/matters/${matterId}/audit/verify-chain`);
export const getDefensibilityReport = (matterId: string) =>
  api.get(`/matters/${matterId}/audit/defensibility-report`);

export default api;
