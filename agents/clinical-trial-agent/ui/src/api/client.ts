/* -----------------------------------------------------------------------
   Axios HTTP client for the Clinical Trial Patient Matching Agent API.
   All endpoints target the FastAPI backend at localhost:8000.
   In dev mode, Vite proxies /api/* -> localhost:8000/*.
   ----------------------------------------------------------------------- */

import axios from "axios";
import type {
  AuditAction,
  AuditLogResponse,
  HealthResponse,
  IRBSubmissionRequest,
  IRBSubmissionResponse,
  MatchRequest,
  MatchResponse,
  TrialPhase,
  TrialSearchParams,
  TrialSearchResponse,
  TrialStatus,
} from "../types";

const api = axios.create({
  baseURL: "/api",
  timeout: 60_000,
  headers: { "Content-Type": "application/json" },
});

/* ---- Match ---- */

export async function submitMatch(
  req: MatchRequest,
): Promise<MatchResponse> {
  const { data } = await api.post<MatchResponse>("/match", req);
  return data;
}

export async function fetchMatch(matchId: string): Promise<MatchResponse> {
  const { data } = await api.get<MatchResponse>(`/matches/${matchId}`);
  return data;
}

/* ---- Trial Search ---- */

export async function searchTrials(
  params: TrialSearchParams,
): Promise<TrialSearchResponse> {
  const { data } = await api.get<TrialSearchResponse>("/trials/search", {
    params: {
      condition: params.condition || undefined,
      intervention: params.intervention || undefined,
      status: params.status || undefined,
      location_state: params.location_state || undefined,
      phase: params.phase || undefined,
      page_size: params.page_size || 20,
      page_token: params.page_token || undefined,
    },
  });
  return data;
}

/* ---- IRB Review ---- */

export async function submitIRBReview(
  req: IRBSubmissionRequest,
): Promise<IRBSubmissionResponse> {
  const { data } = await api.post<IRBSubmissionResponse>("/irb-review", req);
  return data;
}

/* ---- Audit Log ---- */

export interface AuditLogParams {
  user_id?: string;
  patient_id?: string;
  resource_type?: string;
  action?: AuditAction;
  start_date?: string;
  end_date?: string;
  page?: number;
  page_size?: number;
}

export async function fetchAuditLog(
  params: AuditLogParams = {},
): Promise<AuditLogResponse> {
  const { data } = await api.get<AuditLogResponse>("/audit-log", {
    params: {
      user_id: params.user_id || undefined,
      patient_id: params.patient_id || undefined,
      resource_type: params.resource_type || undefined,
      action: params.action || undefined,
      start_date: params.start_date || undefined,
      end_date: params.end_date || undefined,
      page: params.page || 1,
      page_size: params.page_size || 50,
    },
  });
  return data;
}

/* ---- Health ---- */

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export default api;
