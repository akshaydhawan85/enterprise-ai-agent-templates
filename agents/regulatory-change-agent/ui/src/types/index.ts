/* -----------------------------------------------------------------------
   TypeScript types matching the FastAPI Pydantic schemas.
   ----------------------------------------------------------------------- */

export enum Jurisdiction {
  US = "US",
  UK = "UK",
  EU = "EU",
  SG = "SG",
  AU = "AU",
  HK = "HK",
  GLOBAL = "GLOBAL",
}

export enum Authority {
  SEC = "SEC",
  FCA = "FCA",
  ESMA = "ESMA",
  MAS = "MAS",
  APRA = "APRA",
  HKMA = "HKMA",
  OTHER = "OTHER",
}

export enum AssessmentStatus {
  DRAFT = "draft",
  PENDING_REVIEW = "pending_review",
  APPROVED = "approved",
  REJECTED = "rejected",
}

export enum ActionItemPriority {
  CRITICAL = "critical",
  HIGH = "high",
  MEDIUM = "medium",
  LOW = "low",
}

export enum ActionItemStatus {
  OPEN = "open",
  IN_PROGRESS = "in_progress",
  COMPLETED = "completed",
  CANCELLED = "cancelled",
}

/* ---- Regulation ---- */

export interface RegulationOut {
  id: string;
  authority: Authority;
  jurisdiction: Jurisdiction;
  title: string;
  summary: string | null;
  effective_date: string | null;
  full_text_url: string | null;
  sections: Record<string, unknown> | null;
  created_at: string;
}

/* ---- Assessment ---- */

export interface ReasoningStep {
  step: number;
  description: string;
  evidence: string | null;
  confidence: number;
}

export interface AssessmentOut {
  id: string;
  regulation_id: string;
  business_area: string;
  impact_score: number;
  reasoning_chain: ReasoningStep[];
  status: AssessmentStatus;
  created_by: string;
  reviewed_by: string | null;
  created_at: string;
  updated_at: string;
}

/* ---- Action Items ---- */

export interface ActionItemOut {
  id: string;
  assessment_id: string;
  description: string;
  owner: string;
  deadline: string;
  priority: ActionItemPriority;
  status: ActionItemStatus;
  created_at: string;
}

/* ---- Audit Trail ---- */

export interface AuditEntryOut {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor: string;
  timestamp: string;
  previous_hash: string | null;
  current_hash: string;
  details: Record<string, unknown> | null;
}

/* ---- API Requests ---- */

export interface AnalyzeRequest {
  regulation_url?: string | null;
  regulation_text?: string | null;
  jurisdiction: Jurisdiction;
  authority: Authority;
  title: string;
  focus_areas?: string[];
  user: string;
}

export interface ApproveRequest {
  reviewer: string;
  comment?: string | null;
}

export interface RegulationSearchParams {
  jurisdiction?: Jurisdiction;
  authority?: Authority;
  topic?: string;
  date_from?: string;
  date_to?: string;
}

/* ---- API Responses ---- */

export interface AnalyzeResponse {
  assessment_id: string;
  status: string;
  message: string;
}

export interface PaginatedResponse<T = unknown> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface HealthResponse {
  status: string;
  version: string;
  database: string;
  redis: string;
}

export interface AuditVerifyResponse {
  valid: boolean;
  errors: string[];
}

export interface ApproveResponse {
  assessment_id: string;
  status: string;
  message: string;
}

/* ---- Dashboard aggregates (derived client-side) ---- */

export interface DashboardStats {
  totalAssessments: number;
  pendingReviews: number;
  criticalItems: number;
  overdueActions: number;
}

export interface JurisdictionBreakdownRow {
  jurisdiction: string;
  count: number;
}

export interface RegulatoryTimelineEntry {
  regulation_id: string;
  title: string;
  authority: Authority;
  jurisdiction: Jurisdiction;
  effective_date: string;
  days_until_effective: number;
}
