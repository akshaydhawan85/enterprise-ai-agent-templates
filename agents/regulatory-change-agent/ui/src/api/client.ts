/* -----------------------------------------------------------------------
   Axios HTTP client for the Regulatory Change Impact Agent API.
   All endpoints target the FastAPI backend at localhost:8000.
   In dev mode, Vite proxies /api/* -> localhost:8000/*.
   ----------------------------------------------------------------------- */

import axios from "axios";
import type {
  ActionItemOut,
  AnalyzeRequest,
  AnalyzeResponse,
  ApproveRequest,
  ApproveResponse,
  AssessmentOut,
  AuditEntryOut,
  AuditVerifyResponse,
  HealthResponse,
  PaginatedResponse,
  RegulationOut,
  RegulationSearchParams,
} from "../types";

const api = axios.create({
  baseURL: "http://localhost:8000",
  timeout: 30_000,
  headers: { "Content-Type": "application/json" },
});

/* ---- Regulation Analysis ---- */

export async function submitAnalysis(
  req: AnalyzeRequest,
): Promise<AnalyzeResponse> {
  const { data } = await api.post<AnalyzeResponse>("/analyze", req);
  return data;
}

/* ---- Assessments ---- */

export async function fetchAssessments(
  page = 1,
  pageSize = 20,
): Promise<PaginatedResponse<AssessmentOut>> {
  const { data } = await api.get<PaginatedResponse<AssessmentOut>>(
    "/assessments",
    { params: { page, page_size: pageSize } },
  );
  return data;
}

export async function fetchAssessment(id: string): Promise<AssessmentOut> {
  const { data } = await api.get<AssessmentOut>(`/assessments/${id}`);
  return data;
}

export async function approveAssessment(
  id: string,
  req: ApproveRequest,
): Promise<ApproveResponse> {
  const { data } = await api.post<ApproveResponse>(
    `/assessments/${id}/approve`,
    req,
  );
  return data;
}

/* ---- Action Items (derived from assessment detail, or a dedicated endpoint) ---- */

export async function fetchActionItems(
  assessmentId: string,
): Promise<ActionItemOut[]> {
  const { data } = await api.get<ActionItemOut[]>(
    `/assessments/${assessmentId}/actions`,
  );
  return data;
}

/* ---- Regulation Search ---- */

export async function searchRegulations(
  params: RegulationSearchParams,
): Promise<RegulationOut[]> {
  const { data } = await api.get<RegulationOut[]>("/regulations/search", {
    params,
  });
  return data;
}

/* ---- Audit Trail ---- */

export async function fetchAuditTrail(
  entityType: string,
  entityId: string,
): Promise<AuditEntryOut[]> {
  const { data } = await api.get<AuditEntryOut[]>(
    `/audit/${entityType}/${entityId}`,
  );
  return data;
}

export async function verifyAuditChain(): Promise<AuditVerifyResponse> {
  const { data } = await api.post<AuditVerifyResponse>("/audit/verify");
  return data;
}

/* ---- Reviews ---- */

export async function fetchPendingReviews(
  reviewer?: string,
): Promise<AssessmentOut[]> {
  const { data } = await api.get<AssessmentOut[]>("/reviews/pending", {
    params: reviewer ? { reviewer } : {},
  });
  return data;
}

/* ---- Health ---- */

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export default api;
