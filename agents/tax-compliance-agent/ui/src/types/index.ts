/* ------------------------------------------------------------------ */
/* Type definitions mirroring the backend Pydantic / ORM schemas       */
/* ------------------------------------------------------------------ */

export type RiskLevel = "low" | "medium" | "high" | "critical";
export type WorkpaperStatus =
  | "draft"
  | "prepared"
  | "submitted"
  | "under_review"
  | "approved"
  | "returned"
  | "filed";
export type ApprovalTier = "associate" | "manager" | "partner";
export type AuthorityType =
  | "statute"
  | "regulation"
  | "ruling"
  | "case_law"
  | "treaty"
  | "guidance";
export type TaxType =
  | "corporate_income"
  | "individual_income"
  | "vat_gst"
  | "withholding"
  | "transfer_pricing"
  | "payroll"
  | "excise"
  | "property";

/* -- Jurisdiction -- */
export interface Jurisdiction {
  code: string;
  name: string;
  country_code: string;
  parent_code: string | null;
  tax_types: Record<string, unknown>;
}

export interface JurisdictionRequirements {
  code: string;
  name: string;
  filing_requirements: Record<string, unknown>;
  tax_types: Record<string, unknown>;
}

/* -- Research -- */
export interface ResearchRequest {
  query: string;
  jurisdiction_codes: string[];
  tax_types?: TaxType[];
  authority_types?: AuthorityType[];
  engagement_id?: string;
}

export interface Citation {
  authority_type: string;
  citation_ref: string;
  title: string;
  jurisdiction?: string;
}

export interface ResearchResponse {
  id: string;
  query: string;
  analysis: string;
  citations: Citation[];
  risk_level: RiskLevel;
  disclaimer: string;
  jurisdiction_codes: string[];
}

/* -- Workpaper -- */
export interface WorkpaperCreate {
  title: string;
  engagement_id: string;
  entity_name: string;
  tax_year: number;
  jurisdiction_code: string;
  purpose: string;
  preparer_id: string;
  materiality_amount?: number;
}

export interface Workpaper {
  id: string;
  title: string;
  engagement_id: string;
  entity_name: string;
  tax_year: number;
  jurisdiction_code: string;
  status: WorkpaperStatus;
  purpose: string;
  facts: string;
  analysis: string;
  conclusion: string;
  preparer_id: string;
  reviewer_id: string | null;
  materiality_amount: number | null;
  approval_tier: ApprovalTier | null;
  content: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  approved_at: string | null;
}

/* -- Tax Position -- */
export interface TaxPosition {
  id: string;
  workpaper_id: string;
  jurisdiction_code: string;
  tax_type: TaxType;
  description: string;
  amount: number;
  currency: string;
  risk_level: RiskLevel;
  analysis: string;
  disclaimer: string;
  calculation_details: Record<string, unknown>;
  created_at: string;
  citations: Citation[];
  evidence_links: EvidenceLink[];
}

/* -- Evidence -- */
export interface EvidenceDocument {
  id: string;
  engagement_id: string;
  filename: string;
  content_type: string;
  s3_key: string;
  file_hash_sha256: string;
  file_size_bytes: number;
  tags: Record<string, string>;
  uploaded_by: string;
  created_at: string;
}

export interface EvidenceLink {
  id: string;
  document_id: string;
  link_type: string;
  description: string | null;
  document?: EvidenceDocument;
}

export interface EvidenceChain {
  tax_position_id: string;
  description: string;
  amount: string;
  currency: string;
  risk_level: RiskLevel;
  jurisdiction_code: string;
  analysis: string;
  citations: Citation[];
  supporting_documents: SupportingDocument[];
  chain_hash: string;
  chain_complete: boolean;
  completeness_details: CompletenessDetails;
  verified_at: string;
}

export interface SupportingDocument {
  id: string;
  filename: string;
  content_type: string;
  file_hash_sha256: string;
  file_size_bytes: number;
  link_type: string;
  link_description: string | null;
  tags: Record<string, string>;
  uploaded_by: string;
  created_at: string;
}

export interface CompletenessDetails {
  has_citations: boolean;
  citation_count: number;
  authority_types: string[];
  has_supporting_documents: boolean;
  has_calculation_documents: boolean;
  has_authority_documents: boolean;
  total_documents: number;
  issues: string[];
  is_complete: boolean;
}

/* -- Filing Calendar -- */
export interface FilingDeadline {
  jurisdiction_code: string;
  tax_type: string;
  form: string;
  description: string;
  tax_year: number;
  original_due_date: string;
  extended_due_date: string | null;
  extension_months: number;
  extension_form: string;
  days_until_due: number;
  alert_level: string;
  notes: string;
}

/* -- Transfer Pricing -- */
export interface TransferPricingRequest {
  transaction_type: string;
  related_party_country: string;
  tested_party_country: string;
  transaction_amount: number;
  profit_level_indicator?: string;
  tested_pli_value?: number;
}

export interface BenchmarkRange {
  minimum: string;
  q1: string;
  median: string;
  q3: string;
  maximum: string;
}

export interface TransferPricingResult {
  transaction_type: string;
  related_party_country: string;
  tested_party_country: string;
  transaction_amount: string;
  selected_method: Record<string, string>;
  profit_level_indicator: string;
  benchmark_range: BenchmarkRange;
  documentation_requirements: Record<string, unknown>;
  tested_party_result?: {
    pli_value: string;
    within_interquartile_range: boolean;
    within_full_range: boolean;
    compliance_status: string;
    recommended_adjustment: string | null;
  };
  risk_level?: RiskLevel;
  recommendation: string;
}

/* -- Treaty -- */
export interface TreatyProvision {
  article: string;
  rate?: number;
  rates?: { rate: number; threshold_pct: number; condition: string }[];
  definition?: string;
  rules?: string[];
  provisions?: string[];
  notes?: string;
}

export interface TreatyLookup {
  country_a: string;
  country_b: string;
  treaty_exists: boolean;
  treaty_name?: string;
  treaty_reference?: string;
  signed?: string;
  in_force?: string;
  provisions?: Record<string, TreatyProvision>;
  provision?: TreatyProvision | null;
  note?: string;
}

/* -- Approval -- */
export interface ApprovalItem {
  id: string;
  title: string;
  engagement_id: string;
  entity_name: string;
  jurisdiction_code: string;
  status: WorkpaperStatus;
  materiality_amount: number | null;
  approval_tier: ApprovalTier | null;
  preparer_id: string;
  submitted_at: string | null;
}

/* -- Health -- */
export interface HealthCheck {
  status: string;
  version: string;
  database: string;
  redis: string;
  bedrock: string;
}

/* -- Navigation -- */
export type PageId =
  | "dashboard"
  | "research"
  | "positions"
  | "transfer-pricing"
  | "treaties"
  | "calendar"
  | "approvals"
  | "evidence";
