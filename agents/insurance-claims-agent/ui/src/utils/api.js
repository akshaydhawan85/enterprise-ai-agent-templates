const BASE_URL = import.meta.env.VITE_API_URL || "/api";

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// ── Claims ────────────────────────────────────────────────
export const createClaim = (data) =>
  request("/claims", { method: "POST", body: JSON.stringify(data) });

export const listClaims = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/claims${qs ? "?" + qs : ""}`);
};

export const getClaimDetail = (id) => request(`/claims/${id}`);

// ── Documents ─────────────────────────────────────────────
export const uploadDocument = (claimId, formData) =>
  request(`/claims/${claimId}/documents`, {
    method: "POST",
    headers: {},
    body: formData,
  });

// ── Assessment ────────────────────────────────────────────
export const triggerAssessment = (claimId) =>
  request(`/claims/${claimId}/assess`, { method: "POST" });

// ── Fraud ─────────────────────────────────────────────────
export const getFraudAnalysis = (claimId) =>
  request(`/claims/${claimId}/fraud`);

// ── Reserves ──────────────────────────────────────────────
export const getReserves = (claimId) =>
  request(`/claims/${claimId}/reserves`);

// ── Settlement ────────────────────────────────────────────
export const createSettlement = (claimId, data = {}) =>
  request(`/claims/${claimId}/settle`, {
    method: "POST",
    body: JSON.stringify(data),
  });

// ── Approval ──────────────────────────────────────────────
export const approveClaim = (claimId, data) =>
  request(`/claims/${claimId}/approve`, {
    method: "POST",
    body: JSON.stringify(data),
  });

// ── Payment ───────────────────────────────────────────────
export const issuePayment = (claimId, data) =>
  request(`/claims/${claimId}/pay`, {
    method: "POST",
    body: JSON.stringify(data),
  });

// ── Audit ─────────────────────────────────────────────────
export const getAuditTrail = (entityType, entityId) =>
  request(`/audit/${entityType}/${entityId}`);

// ── Health ────────────────────────────────────────────────
export const getHealth = () => request("/health");
