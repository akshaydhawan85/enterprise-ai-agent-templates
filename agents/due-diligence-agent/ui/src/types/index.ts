/* ------------------------------------------------------------------ */
/* Enums matching Python backend models/schemas.py                    */
/* ------------------------------------------------------------------ */

export type DealStatus = "active" | "on_hold" | "closed" | "terminated";
export type DocumentStatus = "pending" | "processing" | "processed" | "failed";
export type FindingSeverity = "critical" | "high" | "medium" | "low" | "informational";
export type FindingStatus = "draft" | "in_review" | "approved" | "needs_revision" | "final" | "rejected";

export type RedFlagCategory =
  | "change_of_control"
  | "mac_clause"
  | "ip_assignment_gap"
  | "consent_requirement"
  | "litigation_contingency"
  | "environmental_liability"
  | "tax_exposure"
  | "employment_obligation"
  | "data_privacy"
  | "anti_corruption"
  | "insurance_gap"
  | "guarantee_indemnity";

export const ALL_RED_FLAG_CATEGORIES: RedFlagCategory[] = [
  "change_of_control",
  "mac_clause",
  "ip_assignment_gap",
  "consent_requirement",
  "litigation_contingency",
  "environmental_liability",
  "tax_exposure",
  "employment_obligation",
  "data_privacy",
  "anti_corruption",
  "insurance_gap",
  "guarantee_indemnity",
];

export const CATEGORY_LABELS: Record<RedFlagCategory, string> = {
  change_of_control: "Change of Control",
  mac_clause: "MAC Clause",
  ip_assignment_gap: "IP Gaps",
  consent_requirement: "Consent Requirements",
  litigation_contingency: "Litigation",
  environmental_liability: "Environmental",
  tax_exposure: "Tax Exposure",
  employment_obligation: "Employment",
  data_privacy: "Data Privacy",
  anti_corruption: "Anti-Corruption",
  insurance_gap: "Insurance",
  guarantee_indemnity: "Guarantees",
};

export type ReviewAction = "submitted" | "approved" | "revision_requested" | "rejected" | "finalized";

/* ------------------------------------------------------------------ */
/* API response shapes                                                */
/* ------------------------------------------------------------------ */

export interface DealRoom {
  id: string;
  name: string;
  deal_type: string;
  target_company: string;
  acquirer_company: string | null;
  status: DealStatus;
  data_room_provider: string | null;
  document_count: number | null;
  finding_count: number | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentRecord {
  id: string;
  deal_room_id: string;
  filename: string;
  original_path: string;
  content_type: string;
  file_size_bytes: number;
  page_count: number | null;
  status: DocumentStatus;
  doc_type: string | null;
  doc_subtype: string | null;
  processed_at: string | null;
  created_at: string;
}

export interface Citation {
  document_id: string;
  filename: string;
  page: number;
  paragraph?: number | null;
  exact_quote: string;
  chunk_id?: string | null;
}

export interface CrossReferenceEntry {
  related_finding_id: string;
  relationship: string;
  explanation?: string;
}

export interface Finding {
  id: string;
  deal_room_id: string;
  title: string;
  description: string;
  category: RedFlagCategory;
  severity: FindingSeverity;
  status: FindingStatus;
  current_version: number;
  citations: Citation[];
  cross_references: CrossReferenceEntry[];
  financial_impact_low: number | null;
  financial_impact_high: number | null;
  recommended_action: string | null;
  attorney_notes: string | null;
  created_by: string;
  approved_by: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SearchResult {
  chunk_id: string;
  document_id: string;
  filename: string;
  content: string;
  page_start: number;
  page_end: number;
  section_title: string | null;
  score: number;
  search_type: "vector" | "keyword" | "hybrid";
}

export interface RiskDashboard {
  [category: string]: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    informational: number;
    total: number;
  };
}

export interface FinancialImpactSummary {
  total_impact_low: number;
  total_impact_high: number;
  by_category: Record<string, { low: number; high: number }>;
}

export interface DealReport {
  metadata: {
    deal_room_id: string;
    deal_name: string;
    target_company: string;
    acquirer_company: string | null;
    deal_type: string;
    generated_at: string;
    total_findings: number;
    document_stats: {
      total_documents: number;
      total_size_bytes: number;
      by_type: Record<string, { count: number; total_size_bytes: number }>;
    };
  };
  executive_summary: string;
  risk_dashboard: RiskDashboard;
  findings_by_category: Record<string, Finding[]>;
  findings_by_severity: Record<string, Finding[]>;
  cross_reference_findings: Finding[];
  financial_impact_summary: FinancialImpactSummary;
  document_coverage: Record<string, unknown>;
  recommendations: Array<{
    type: string;
    priority: string;
    title: string;
    description: string;
    findings: string[];
    estimated_amount?: number;
  }>;
}

export interface ReviewHistoryEntry {
  action: ReviewAction;
  reviewer_name: string;
  comments: string | null;
  revision_instructions: string | null;
  version_reviewed: number;
  created_at: string;
}

export interface VersionHistoryEntry {
  version_number: number;
  title: string;
  severity: string;
  status: string;
  change_reason: string;
  changed_by: string;
  created_at: string;
}

export interface AnalysisResult {
  ingestion: { pending: number; processed: number; failed: number };
  extraction: { documents: number; clauses_extracted: number };
  red_flags: number;
  findings: number;
  cross_references: number;
  report: Record<string, unknown>;
}
