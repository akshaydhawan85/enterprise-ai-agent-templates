/**
 * API client for the M&A Due Diligence Agent backend.
 *
 * All endpoints follow the pattern:
 *   /api/v1/deals/{dealRoomId}/...
 */

import type {
  AnalysisResult,
  DealReport,
  DealRoom,
  DocumentRecord,
  Finding,
  FindingSeverity,
  FindingStatus,
  RedFlagCategory,
  ReviewAction,
  SearchResult,
} from "../types";

const BASE = "/api/v1";

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const token = localStorage.getItem("auth_token") ?? "";
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

/* ------------------------------------------------------------------ */
/* Deal rooms                                                         */
/* ------------------------------------------------------------------ */

export function createDealRoom(payload: {
  name: string;
  deal_type: string;
  target_company: string;
  acquirer_company?: string;
  data_room_provider?: string;
  data_room_project_id?: string;
}): Promise<DealRoom> {
  return request("POST", "/deals", payload);
}

export function getDealRoom(dealRoomId: string): Promise<DealRoom> {
  return request("GET", `/deals/${dealRoomId}`);
}

/* ------------------------------------------------------------------ */
/* Documents                                                          */
/* ------------------------------------------------------------------ */

export async function uploadDocument(
  dealRoomId: string,
  file: File,
  originalPath = "/uploads/",
): Promise<DocumentRecord> {
  const token = localStorage.getItem("auth_token") ?? "";
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(
    `${BASE}/deals/${dealRoomId}/documents?original_path=${encodeURIComponent(originalPath)}`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    },
  );
  if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  return res.json() as Promise<DocumentRecord>;
}

export function listDocuments(
  dealRoomId: string,
  params?: { doc_type?: string; status?: string },
): Promise<DocumentRecord[]> {
  const qs = new URLSearchParams(params as Record<string, string>).toString();
  return request("GET", `/deals/${dealRoomId}/documents${qs ? `?${qs}` : ""}`);
}

/* ------------------------------------------------------------------ */
/* Analysis                                                           */
/* ------------------------------------------------------------------ */

export function runAnalysis(
  dealRoomId: string,
  payload: {
    document_ids?: string[];
    categories?: RedFlagCategory[];
  } = {},
): Promise<AnalysisResult> {
  return request("POST", `/deals/${dealRoomId}/analyze`, {
    deal_room_id: dealRoomId,
    ...payload,
  });
}

/* ------------------------------------------------------------------ */
/* Search (via chat endpoint wrapping search_documents tool)          */
/* ------------------------------------------------------------------ */

export function searchDocuments(
  dealRoomId: string,
  query: string,
  searchType: "hybrid" | "vector" | "keyword" = "hybrid",
): Promise<{ response: string; messages: unknown[] }> {
  return request("POST", `/deals/${dealRoomId}/chat`, {
    message: `Search the documents for: ${query} (prefer ${searchType} search)`,
    history: [],
  });
}

/* ------------------------------------------------------------------ */
/* Findings                                                           */
/* ------------------------------------------------------------------ */

export function listFindings(
  dealRoomId: string,
  filters?: {
    category?: RedFlagCategory;
    severity?: FindingSeverity;
    status?: FindingStatus;
    approved_only?: boolean;
  },
): Promise<Finding[]> {
  const params = new URLSearchParams();
  if (filters?.category) params.set("category", filters.category);
  if (filters?.severity) params.set("severity", filters.severity);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.approved_only) params.set("approved_only", "true");
  const qs = params.toString();
  return request("GET", `/deals/${dealRoomId}/findings${qs ? `?${qs}` : ""}`);
}

export function createFinding(
  dealRoomId: string,
  payload: {
    title: string;
    description: string;
    category: RedFlagCategory;
    severity: FindingSeverity;
    citations: Array<{
      document_id: string;
      filename: string;
      page: number;
      exact_quote: string;
    }>;
    financial_impact_low?: number;
    financial_impact_high?: number;
    recommended_action?: string;
  },
): Promise<Finding> {
  return request("POST", `/deals/${dealRoomId}/findings`, payload);
}

export function updateFinding(
  dealRoomId: string,
  findingId: string,
  payload: {
    title?: string;
    description?: string;
    severity?: FindingSeverity;
    change_reason: string;
  },
): Promise<Finding> {
  return request("PUT", `/deals/${dealRoomId}/findings/${findingId}`, payload);
}

/* ------------------------------------------------------------------ */
/* Reviews                                                            */
/* ------------------------------------------------------------------ */

export function reviewFinding(
  dealRoomId: string,
  findingId: string,
  payload: {
    action: ReviewAction;
    comments?: string;
    revision_instructions?: string;
  },
): Promise<Finding> {
  return request(
    "POST",
    `/deals/${dealRoomId}/findings/${findingId}/review`,
    payload,
  );
}

export function getFindingHistory(
  dealRoomId: string,
  findingId: string,
): Promise<{
  versions: Array<{
    version_number: number;
    title: string;
    severity: string;
    status: string;
    change_reason: string;
    changed_by: string;
    created_at: string;
  }>;
  reviews: Array<{
    action: string;
    reviewer_name: string;
    comments: string | null;
    revision_instructions: string | null;
    version_reviewed: number;
    created_at: string;
  }>;
}> {
  return request(
    "GET",
    `/deals/${dealRoomId}/findings/${findingId}/history`,
  );
}

/* ------------------------------------------------------------------ */
/* Reports                                                            */
/* ------------------------------------------------------------------ */

export function getDealReport(
  dealRoomId: string,
  includeDraft = true,
): Promise<DealReport> {
  return request(
    "GET",
    `/deals/${dealRoomId}/report?format=json&include_draft=${includeDraft}`,
  );
}
