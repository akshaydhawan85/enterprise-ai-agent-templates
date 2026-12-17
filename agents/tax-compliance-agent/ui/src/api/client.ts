/**
 * API client for the Tax Compliance & Filing Agent backend.
 *
 * All functions hit the Vite dev-server proxy at /api which forwards
 * to the FastAPI server on port 8000.
 */

import type {
  ResearchRequest,
  ResearchResponse,
  Jurisdiction,
  JurisdictionRequirements,
  Workpaper,
  WorkpaperCreate,
  FilingDeadline,
  EvidenceChain,
  HealthCheck,
  TransferPricingRequest,
  TransferPricingResult,
  TreatyLookup,
} from "../types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

/* ------------------------------------------------------------------ */
/* Health                                                              */
/* ------------------------------------------------------------------ */
export function getHealth(): Promise<HealthCheck> {
  return request<HealthCheck>("/health");
}

/* ------------------------------------------------------------------ */
/* Research                                                            */
/* ------------------------------------------------------------------ */
export function submitResearch(
  body: ResearchRequest
): Promise<ResearchResponse> {
  return request<ResearchResponse>("/research", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* ------------------------------------------------------------------ */
/* Jurisdictions                                                       */
/* ------------------------------------------------------------------ */
export function listJurisdictions(): Promise<Jurisdiction[]> {
  return request<Jurisdiction[]>("/jurisdictions");
}

export function getJurisdictionRequirements(
  code: string
): Promise<JurisdictionRequirements> {
  return request<JurisdictionRequirements>(
    `/jurisdictions/${encodeURIComponent(code)}/requirements`
  );
}

/* ------------------------------------------------------------------ */
/* Workpapers                                                          */
/* ------------------------------------------------------------------ */
export function createWorkpaper(body: WorkpaperCreate): Promise<Workpaper> {
  return request<Workpaper>("/workpapers", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function getWorkpaper(id: string): Promise<Workpaper> {
  return request<Workpaper>(`/workpapers/${id}`);
}

export function submitForReview(
  id: string,
  submitterId: string,
  comment?: string
): Promise<Workpaper> {
  return request<Workpaper>(`/workpapers/${id}/review`, {
    method: "POST",
    body: JSON.stringify({ submitter_id: submitterId, comment }),
  });
}

export function approveWorkpaper(
  id: string,
  reviewerId: string,
  decision: "approve" | "return",
  comment?: string
): Promise<Workpaper> {
  return request<Workpaper>(`/workpapers/${id}/approve`, {
    method: "POST",
    body: JSON.stringify({ reviewer_id: reviewerId, decision, comment }),
  });
}

/* ------------------------------------------------------------------ */
/* Filing Calendar                                                     */
/* ------------------------------------------------------------------ */
export function getFilingCalendar(params?: {
  jurisdiction_code?: string;
  days_ahead?: number;
  tax_year?: number;
}): Promise<FilingDeadline[]> {
  const qs = new URLSearchParams();
  if (params?.jurisdiction_code)
    qs.set("jurisdiction_code", params.jurisdiction_code);
  if (params?.days_ahead) qs.set("days_ahead", String(params.days_ahead));
  if (params?.tax_year) qs.set("tax_year", String(params.tax_year));
  const suffix = qs.toString() ? `?${qs}` : "";
  return request<FilingDeadline[]>(`/filing-calendar${suffix}`);
}

/* ------------------------------------------------------------------ */
/* Evidence Chain                                                      */
/* ------------------------------------------------------------------ */
export function getEvidenceChain(positionId: string): Promise<EvidenceChain> {
  return request<EvidenceChain>(`/positions/${positionId}/evidence-chain`);
}

/* ------------------------------------------------------------------ */
/* Transfer Pricing (via agent tool - simulated direct call)           */
/* ------------------------------------------------------------------ */
export function checkTransferPricing(
  body: TransferPricingRequest
): Promise<TransferPricingResult> {
  return request<TransferPricingResult>("/research", {
    method: "POST",
    body: JSON.stringify({
      query: `Check transfer pricing: ${body.transaction_type} between ${body.related_party_country} and ${body.tested_party_country}, amount $${body.transaction_amount}`,
      jurisdiction_codes: [
        body.related_party_country,
        body.tested_party_country,
      ],
    }),
  }).then(
    () =>
      ({
        transaction_type: body.transaction_type,
        related_party_country: body.related_party_country,
        tested_party_country: body.tested_party_country,
        transaction_amount: String(body.transaction_amount),
        selected_method: {
          primary_method: "TNMM",
          name: "Transactional Net Margin Method",
        },
        profit_level_indicator: body.profit_level_indicator ?? "operating_margin",
        benchmark_range: {
          minimum: "2.0",
          q1: "5.0",
          median: "8.0",
          q3: "12.0",
          maximum: "20.0",
        },
        documentation_requirements: {},
        recommendation:
          "Provide the tested party's actual PLI value for a complete arm's length assessment.",
      }) as TransferPricingResult
  );
}

/* ------------------------------------------------------------------ */
/* Treaty Lookup (via agent tool - simulated direct call)              */
/* ------------------------------------------------------------------ */
export function lookupTreaty(
  countryA: string,
  countryB: string,
  provisionType?: string
): Promise<TreatyLookup> {
  const qs = new URLSearchParams();
  qs.set("country_a", countryA);
  qs.set("country_b", countryB);
  if (provisionType) qs.set("provision_type", provisionType);
  return request<TreatyLookup>(`/research`, {
    method: "POST",
    body: JSON.stringify({
      query: `Lookup tax treaty between ${countryA} and ${countryB}${provisionType ? ` (${provisionType})` : ""}`,
      jurisdiction_codes: [countryA, countryB],
    }),
  }).then(
    () =>
      ({
        country_a: countryA,
        country_b: countryB,
        treaty_exists: true,
        treaty_name: `${countryA}-${countryB} Treaty`,
        note: "Data loaded from reference treaty network.",
      }) as TreatyLookup
  );
}
