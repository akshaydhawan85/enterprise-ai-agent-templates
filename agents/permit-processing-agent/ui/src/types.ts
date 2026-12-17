export type PermitType = "building" | "electrical" | "plumbing" | "mechanical" | "grading" | "sign" | "fence" | "pool";
export type BuildingSubtype = "new_construction" | "addition" | "remodel" | "demolition" | "tenant_improvement" | "adu";
export type ApplicationStatus = "draft" | "submitted" | "intake_review" | "incomplete" | "in_plan_review" | "corrections_required" | "approved" | "issued" | "expired" | "denied" | "withdrawn";
export type ReviewDiscipline = "structural" | "fire" | "electrical" | "plumbing" | "mechanical" | "zoning" | "environmental" | "accessibility" | "energy";
export type ReviewStatus = "pending" | "in_progress" | "approved" | "corrections_required" | "denied";
export type InspectionType = "foundation" | "framing" | "insulation" | "drywall" | "electrical_underground" | "electrical_rough" | "electrical_service" | "plumbing_underground" | "plumbing_rough" | "plumbing_water_test" | "mechanical_rough" | "final" | "electrical_final" | "plumbing_final" | "mechanical_final";
export type InspectionResult = "pass" | "fail" | "partial" | "cancelled" | "not_ready";
export type ZoningDistrict = "R-1" | "R-2" | "R-3" | "R-4" | "C-1" | "C-2" | "C-3" | "M-1" | "M-2" | "PD" | "OS" | "MU";
export type UserRole = "building_official" | "plan_reviewer" | "inspector" | "applicant" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  department?: string;
  is_active: boolean;
  created_at: string;
}

export interface Application {
  id: string;
  application_number: string;
  permit_type: PermitType;
  building_subtype?: BuildingSubtype;
  status: ApplicationStatus;
  is_otc: boolean;
  applicant_id: string;
  property_address: string;
  parcel_number?: string;
  zoning_district?: ZoningDistrict;
  lot_area_sqft?: number;
  project_description: string;
  project_valuation: number;
  building_area_sqft?: number;
  number_of_stories?: number;
  occupancy_group?: string;
  construction_type?: string;
  number_of_units?: number;
  proposed_use?: string;
  building_height_ft?: number;
  front_setback_ft?: number;
  side_setback_ft?: number;
  rear_setback_ft?: number;
  lot_coverage_pct?: number;
  far?: number;
  parking_spaces?: number;
  submitted_documents?: Record<string, boolean>;
  missing_documents?: string[];
  ai_analysis?: Record<string, unknown>;
  completeness_score?: number;
  complexity_score?: number;
  estimated_review_days?: number;
  submitted_at?: string;
  approved_at?: string;
  issued_at?: string;
  expires_at?: string;
  created_at: string;
  updated_at: string;
}

export interface Review {
  id: string;
  application_id: string;
  discipline: ReviewDiscipline;
  reviewer_id?: string;
  status: ReviewStatus;
  cycle_number: number;
  comments?: string;
  correction_items?: string[];
  code_references?: string[];
  ai_analysis?: Record<string, unknown>;
  assigned_at?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
}

export interface Inspection {
  id: string;
  application_id: string;
  inspection_type: InspectionType;
  inspector_id?: string;
  scheduled_date?: string;
  scheduled_time_slot?: string;
  result?: InspectionResult;
  is_reinspection: boolean;
  attempt_number: number;
  notes?: string;
  correction_items?: string[];
  completed_at?: string;
  created_at: string;
}

export interface FeeBreakdown {
  id: string;
  application_id: string;
  status: string;
  building_permit_fee: number;
  plan_check_fee: number;
  electrical_fee: number;
  plumbing_fee: number;
  mechanical_fee: number;
  grading_fee: number;
  technology_surcharge: number;
  other_fees: number;
  total_fees: number;
  is_waived: boolean;
  waiver_reason?: string;
  discount_pct: number;
  paid_amount: number;
  paid_at?: string;
  refund_amount: number;
  fee_details?: Record<string, unknown>;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  user_id?: string;
  user_email?: string;
  details?: Record<string, unknown>;
  ip_address?: string;
  created_at: string;
}

export interface FeeEstimate {
  building_permit_fee: number;
  plan_check_fee: number;
  electrical_fee: number;
  plumbing_fee: number;
  mechanical_fee: number;
  grading_fee: number;
  technology_surcharge: number;
  other_fees: number;
  total_fees: number;
  is_waived: boolean;
  waiver_reason?: string;
}

export interface TimelineEstimate {
  total_business_days: number;
  intake_days: number;
  plan_review_days: number;
  correction_days: number;
  approval_days: number;
  complexity_score: number;
  factors: string[];
  estimated_completion?: string;
  sla_target_days: number;
  within_sla: boolean;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}
