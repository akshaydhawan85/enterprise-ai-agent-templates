/** Shared TypeScript types for Well Planning Agent UI. */

export type WellType = "vertical" | "deviated_s" | "deviated_j" | "horizontal" | "extended_reach" | "multilateral";
export type WellStatus = "planning" | "approved" | "drilling" | "completing" | "producing" | "suspended" | "plugged";
export type CasingType = "conductor" | "surface" | "intermediate" | "production" | "liner";
export type MudType = "wbm" | "obm" | "sbm";
export type RiskCategory =
  | "lost_circulation"
  | "stuck_pipe"
  | "kick"
  | "wellbore_instability"
  | "equipment_failure"
  | "h2s_exposure"
  | "shallow_water_flow"
  | "environmental";
export type UserRole = "drilling_engineer" | "geologist" | "reservoir_engineer" | "hse_manager" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Well {
  id: string;
  name: string;
  api_number: string | null;
  field_name: string;
  basin: string | null;
  county: string | null;
  state: string;
  country: string;
  well_type: WellType;
  status: WellStatus;
  surface_latitude: number;
  surface_longitude: number;
  target_latitude: number | null;
  target_longitude: number | null;
  ground_elevation_ft: number;
  kelly_bushing_ft: number;
  water_depth_ft: number | null;
  total_depth_md_ft: number;
  total_depth_tvd_ft: number;
  spud_date: string | null;
  target_completion_date: string | null;
  operator: string;
  rig_name: string | null;
  objective: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface WellListResponse {
  wells: Well[];
  total: number;
  page: number;
  page_size: number;
}

export interface SurveyPoint {
  md_ft: number;
  inclination_deg: number;
  azimuth_deg: number;
  tvd_ft: number;
  northing_ft: number;
  easting_ft: number;
  vertical_section_ft: number;
  dogleg_severity: number;
}

export interface Trajectory {
  id: string;
  well_id: string;
  version: number;
  is_active: boolean;
  kickoff_depth_ft: number;
  build_rate_deg_per_100ft: number;
  target_inclination_deg: number;
  target_azimuth_deg: number;
  max_dogleg_severity: number;
  survey_points: SurveyPoint[];
  torque_drag_results: Record<string, unknown>;
  anti_collision_results: Record<string, unknown>;
  created_at: string;
}

export interface CasingDesign {
  id: string;
  well_id: string;
  casing_type: CasingType;
  outer_diameter_in: number;
  weight_lb_per_ft: number;
  grade: string;
  setting_depth_md_ft: number;
  setting_depth_tvd_ft: number;
  burst_rating_psi: number;
  collapse_rating_psi: number;
  tensile_rating_lbs: number;
  burst_safety_factor: number;
  collapse_safety_factor: number;
  tension_safety_factor: number;
  cement_top_md_ft: number | null;
  design_details: Record<string, unknown>;
}

export interface MudProgram {
  id: string;
  well_id: string;
  hole_section: string;
  depth_from_ft: number;
  depth_to_ft: number;
  mud_type: MudType;
  mud_weight_ppg: number;
  ecd_ppg: number | null;
  pore_pressure_ppg: number | null;
  frac_gradient_ppg: number | null;
  additives: Record<string, unknown>;
  properties: Record<string, unknown>;
}

export interface CostEstimate {
  id: string;
  well_id: string;
  afe_number: string | null;
  drilling_days: number;
  rig_day_rate_usd: number;
  rig_cost_usd: number;
  total_estimate_usd: number;
  actual_cost_usd: number | null;
  cost_per_foot_usd: number | null;
  time_depth_curve: Array<{ day: number; depth_ft: number; activity: string }>;
  cost_breakdown: Record<string, unknown>;
}

export interface RiskAssessment {
  id: string;
  well_id: string;
  category: RiskCategory;
  probability: number;
  consequence: number;
  risk_score: number;
  description: string;
  mitigation: string;
  risk_details: Record<string, unknown>;
}

export interface AuditEntry {
  id: string;
  user_id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  changes: Record<string, unknown>;
  created_at: string;
}

export interface AgentChatResponse {
  response: string;
  tool_calls: Array<{
    tool: string;
    input: Record<string, unknown>;
    output: Record<string, unknown>;
    success: boolean;
  }>;
  well_id: string | null;
  recommendations: string[];
}
