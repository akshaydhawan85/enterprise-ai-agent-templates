/* Domain types for the Quality Inspection UI */

export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export type UserRole = "quality_manager" | "inspector" | "engineer" | "supplier_quality" | "admin";

export interface Inspection {
  id: string;
  inspection_number: string;
  inspection_type: InspectionType;
  result: InspectionResult;
  part_number: string;
  part_name: string;
  lot_number?: string;
  lot_size?: number;
  sample_size?: number;
  work_order?: string;
  supplier_id?: string;
  inspector_id: string;
  notes?: string;
  created_at: string;
  completed_at?: string;
}

export type InspectionType = "incoming" | "in_process" | "final" | "first_article" | "periodic";
export type InspectionResult = "pass" | "fail" | "conditional" | "pending";

export interface Defect {
  id: string;
  inspection_id: string;
  defect_code: string;
  category: string;
  severity: DefectSeverity;
  description: string;
  location?: string;
  root_cause_category?: string;
  quantity: number;
  photo_urls?: string[];
  created_at: string;
}

export type DefectSeverity = "critical" | "major" | "minor" | "observation";

export interface Measurement {
  id: string;
  inspection_id: string;
  characteristic: string;
  nominal: number;
  usl: number;
  lsl: number;
  actual: number;
  unit: string;
  in_spec: boolean;
  subgroup_id?: number;
  created_at: string;
}

export interface SPCChartConfig {
  id: string;
  name: string;
  chart_type: ChartType;
  part_number: string;
  characteristic: string;
  usl?: number;
  lsl?: number;
  target?: number;
  subgroup_size: number;
  center_line?: number;
  ucl?: number;
  lcl?: number;
  is_active: boolean;
  created_at: string;
}

export type ChartType = "xbar_r" | "xbar_s" | "i_mr" | "p_chart" | "np_chart" | "c_chart" | "u_chart";

export interface SPCDataPoint {
  id: string;
  chart_config_id: string;
  subgroup_number: number;
  values: number[];
  subgroup_mean?: number;
  subgroup_range?: number;
  subgroup_std?: number;
  defective_count?: number;
  defect_count?: number;
  sample_size?: number;
  timestamp: string;
}

export interface SPCAnalysisResult {
  chart_type: string;
  primary_chart: {
    name: string;
    center_line: number;
    ucl: number;
    lcl: number;
    data_points: Array<{ subgroup: number; value: number; in_control: boolean }>;
  };
  secondary_chart?: {
    name: string;
    center_line: number;
    ucl: number;
    lcl: number;
    data_points: Array<{ subgroup: number; value: number; in_control: boolean }>;
  };
  is_in_control: boolean;
  violations: Array<{ rule: number; name: string; description: string; points: number[] }>;
  sigma_estimate: number;
  recommendations: string[];
}

export interface CapabilityResult {
  cp: number;
  cpk: number;
  pp: number;
  ppk: number;
  sigma_level: number;
  dpmo: number;
  mean: number;
  std_dev: number;
  within_std_dev: number;
  overall_std_dev: number;
  is_normal: boolean;
  normality_p_value: number;
  benchmark: string;
  sample_size: number;
}

export interface CAPA {
  id: string;
  capa_number: string;
  title: string;
  defect_id?: string;
  status: CAPAStatus;
  priority: CAPAPriority;
  owner_id: string;
  supplier_id?: string;
  d1_team?: Array<{ name: string; role: string }>;
  d2_problem_description?: string;
  d4_root_cause?: string;
  d4_five_why?: string[];
  effectiveness_verified: boolean;
  due_date?: string;
  closed_at?: string;
  created_at: string;
  updated_at: string;
}

export type CAPAStatus = "open" | "d1_team" | "d2_problem" | "d3_containment" | "d4_root_cause" | "d5_corrective" | "d6_implement" | "d7_prevent" | "d8_close" | "closed" | "verified";
export type CAPAPriority = "low" | "medium" | "high" | "critical";

export interface Supplier {
  id: string;
  supplier_code: string;
  name: string;
  contact_email?: string;
  classification: SupplierClassification;
  composite_score: number;
  quality_ppm: number;
  on_time_delivery: number;
  capa_responsiveness_days: number;
  audit_score: number;
  total_parts_delivered: number;
  total_defects: number;
  is_active: boolean;
  created_at: string;
}

export type SupplierClassification = "preferred" | "approved" | "conditional" | "disqualified";

export interface SamplingResult {
  lot_size: number;
  aql: number;
  inspection_level: string;
  code_letter: string;
  sample_size: number;
  accept_number: number;
  reject_number: number;
  plan_type: string;
}

export interface ParetoResult {
  categories: string[];
  counts: number[];
  cumulative_percentages: number[];
  vital_few: string[];
  trivial_many: string[];
  vital_few_percentage: number;
  total_defects: number;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: Array<{ tool: string; input: Record<string, unknown>; output: Record<string, unknown> }>;
  timestamp: string;
}

export interface AuditLogEntry {
  id: string;
  user_id?: string;
  action: string;
  entity_type: string;
  entity_id: string;
  details?: Record<string, unknown>;
  ip_address?: string;
  timestamp: string;
}
