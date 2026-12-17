/* API client for the Contract Review Agent backend. */

const BASE_URL = "/api/v1";

function getHeaders(): HeadersInit {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = localStorage.getItem("cra_token");
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: { ...getHeaders(), ...options?.headers },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: response.statusText }));
    throw new Error(error.error || error.detail || "Request failed");
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

/* Auth */
export const login = (email: string, password: string) =>
  request<{ access_token: string; role: string; expires_in: number }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

export const register = (email: string, password: string, full_name: string, role: string) =>
  request("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, full_name, role }),
  });

/* Contracts */
export const listContracts = (page = 1, pageSize = 20) =>
  request<{ items: unknown[]; total: number; page: number; page_size: number }>(
    `/contracts?page=${page}&page_size=${pageSize}`
  );

export const getContract = (id: string) => request<unknown>(`/contracts/${id}`);

export const uploadContract = async (file: File, contractType: string, position: string, counterparty?: string) => {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("contract_type", contractType);
  formData.append("company_position", position);
  if (counterparty) formData.append("counterparty", counterparty);

  const token = localStorage.getItem("cra_token");
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const response = await fetch(`${BASE_URL}/contracts`, {
    method: "POST",
    headers,
    body: formData,
  });
  if (!response.ok) throw new Error("Upload failed");
  return response.json();
};

export const deleteContract = (id: string) =>
  request(`/contracts/${id}`, { method: "DELETE" });

/* Analysis */
export const triggerAnalysis = (contractId: string) =>
  request("/analysis/trigger", {
    method: "POST",
    body: JSON.stringify({ contract_id: contractId }),
  });

export const getReviews = (contractId: string) =>
  request<unknown[]>(`/analysis/reviews/${contractId}`);

export const getRiskSummary = (contractId: string) =>
  request(`/analysis/risk-summary/${contractId}`);

export const getObligations = (contractId: string) =>
  request(`/analysis/obligations/${contractId}`);

export const getComparison = (contractId: string) =>
  request(`/analysis/comparison/${contractId}`);

export const getSummary = (contractId: string) =>
  request(`/analysis/summary/${contractId}`);

/* Redlines */
export const getRedlines = (contractId: string) =>
  request<unknown[]>(`/redlines/${contractId}`);

export const acceptRedline = (redlineId: string, accepted: boolean) =>
  request("/redlines/accept", {
    method: "POST",
    body: JSON.stringify({ redline_id: redlineId, is_accepted: accepted }),
  });

/* Playbook */
export const listPlaybookRules = () => request<unknown[]>("/playbook/rules");

export const createPlaybookRule = (rule: unknown) =>
  request("/playbook/rules", { method: "POST", body: JSON.stringify(rule) });

export const updatePlaybookRule = (id: string, update: unknown) =>
  request(`/playbook/rules/${id}`, { method: "PATCH", body: JSON.stringify(update) });

export const deletePlaybookRule = (id: string) =>
  request(`/playbook/rules/${id}`, { method: "DELETE" });

/* Audit */
export const getAuditLog = (contractId: string) =>
  request(`/audit/contract/${contractId}`);

export const validateAuditChain = (contractId: string) =>
  request(`/audit/validate/${contractId}`);
