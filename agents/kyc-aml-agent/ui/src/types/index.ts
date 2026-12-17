/** KYC/AML UI Type Definitions */

export type RiskLevel = "low" | "medium" | "high" | "critical";
export type AlertStatus = "new" | "acknowledged" | "investigating" | "escalated" | "resolved" | "false_positive";
export type CaseStatus = "new" | "investigating" | "escalated" | "resolved" | "sar_filed" | "closed";
export type SARStatus = "draft" | "review" | "approved" | "filed" | "acknowledged";
export type ScreeningStatus = "pending" | "in_progress" | "completed" | "failed";

export interface Customer {
  id: string;
  full_name: string;
  date_of_birth?: string;
  nationality?: string;
  country_of_residence?: string;
  id_document_type?: string;
  id_document_number?: string;
  address?: string;
  business_type?: string;
  industry?: string;
  email?: string;
  phone?: string;
  source_of_funds?: string;
  created_at: string;
}

export interface SanctionsMatch {
  list_type: string;
  list_entry_id: string;
  matched_name: string;
  match_score: number;
  entry_type: string;
  program?: string;
  aliases: string[];
  country?: string;
  remarks?: string;
  listed_date?: string;
  source_url?: string;
}

export interface PEPMatch {
  pep_id: string;
  matched_name: string;
  match_score: number;
  position: string;
  country: string;
  level: string;
  status: string;
  start_date?: string;
  end_date?: string;
  associates: string[];
  family_members: string[];
  source?: string;
}

export interface AdverseMediaHit {
  article_id: string;
  title: string;
  source: string;
  published_date?: string;
  url?: string;
  snippet: string;
  relevance_score: number;
  categories: string[];
  sentiment_score: number;
  entities_mentioned: string[];
}

export interface TransactionPattern {
  customer_id: string;
  total_transactions: number;
  total_volume_usd: number;
  average_transaction_usd: number;
  max_transaction_usd: number;
  unique_counterparties: number;
  high_risk_country_transactions: number;
  flags: string[];
  velocity_anomaly_score: number;
  geographic_risk_score: number;
  counterparty_risk_score: number;
  details?: string;
}

export interface RiskScoreBreakdown {
  overall_score: number;
  risk_level: RiskLevel;
  sanctions_score: number;
  pep_score: number;
  adverse_media_score: number;
  transaction_score: number;
  geography_score: number;
  industry_score: number;
  weights: Record<string, number>;
  factors: string[];
  recommended_action: string;
}

export interface ScreeningResult {
  screening_id: string;
  customer: Customer;
  status: ScreeningStatus;
  sanctions_matches: SanctionsMatch[];
  pep_matches: PEPMatch[];
  adverse_media_hits: AdverseMediaHit[];
  transaction_analysis?: TransactionPattern;
  risk_breakdown?: RiskScoreBreakdown;
  agent_reasoning?: string;
  recommended_action?: string;
  created_at: string;
  completed_at?: string;
}

export interface Alert {
  id: string;
  screening_id: string;
  customer_id: string;
  customer_name: string;
  risk_level: RiskLevel;
  risk_score: number;
  alert_type: string;
  summary: string;
  status: AlertStatus;
  assigned_to?: string;
  acknowledged_by?: string;
  acknowledged_at?: string;
  created_at: string;
}

export interface CaseEvidence {
  id: string;
  evidence_type: string;
  title: string;
  content: Record<string, unknown>;
  added_by: string;
  added_at: string;
}

export interface Case {
  id: string;
  customer_id: string;
  customer_name: string;
  alert_ids: string[];
  screening_ids: string[];
  status: CaseStatus;
  risk_level: RiskLevel;
  assigned_to?: string;
  summary: string;
  evidence: CaseEvidence[];
  notes: string[];
  escalated_to?: string;
  escalation_reason?: string;
  resolution?: string;
  sar_id?: string;
  created_at: string;
  updated_at?: string;
  closed_at?: string;
}

export interface SARNarrative {
  who: string;
  what: string;
  when: string;
  where: string;
  why: string;
  how: string;
  full_narrative: string;
}

export interface SAR {
  id: string;
  case_id: string;
  customer_id: string;
  customer_name: string;
  filing_type: string;
  status: SARStatus;
  amount_involved?: number;
  activity_start_date?: string;
  activity_end_date?: string;
  suspicious_activity_types: string[];
  narrative?: SARNarrative;
  law_enforcement_contact: boolean;
  prepared_by?: string;
  reviewed_by?: string;
  filed_at?: string;
  fincen_confirmation?: string;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor: string;
  previous_state?: Record<string, unknown>;
  new_state?: Record<string, unknown>;
  metadata: Record<string, unknown>;
  timestamp: string;
  previous_hash?: string;
  entry_hash?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}
