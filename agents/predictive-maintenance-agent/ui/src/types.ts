/* Domain types for the Predictive Maintenance UI. */

export type AssetStatus =
  | "operational"
  | "degraded"
  | "warning"
  | "critical"
  | "down"
  | "maintenance"
  | "decommissioned";

export type AssetType =
  | "pump"
  | "motor"
  | "compressor"
  | "conveyor"
  | "transformer"
  | "cnc_machine"
  | "hvac"
  | "generator"
  | "turbine"
  | "heat_exchanger";

export type SensorType =
  | "vibration"
  | "temperature"
  | "pressure"
  | "current"
  | "flow_rate"
  | "oil_level"
  | "humidity"
  | "rpm"
  | "dissolved_gas"
  | "noise";

export type AnomalySeverity = "info" | "warning" | "critical" | "emergency";

export type WorkOrderStatus =
  | "draft"
  | "pending"
  | "scheduled"
  | "in_progress"
  | "completed"
  | "cancelled";

export type WorkOrderPriority =
  | "low"
  | "medium"
  | "high"
  | "urgent"
  | "emergency";

export type MaintenanceStrategy =
  | "reactive"
  | "preventive"
  | "predictive"
  | "prescriptive";

export type PartCriticality = "vital" | "essential" | "desirable";

export interface Asset {
  id: string;
  name: string;
  asset_tag: string;
  asset_type: AssetType;
  manufacturer: string | null;
  model_number: string | null;
  location: string;
  status: AssetStatus;
  criticality: number;
  health_index: number;
  operating_hours: number;
  failure_cost_per_hour: number;
  created_at: string;
  updated_at: string;
}

export interface Sensor {
  id: string;
  asset_id: string;
  name: string;
  sensor_type: SensorType;
  unit: string;
  min_threshold: number | null;
  max_threshold: number | null;
  failure_threshold: number | null;
  is_active: boolean;
}

export interface SensorReading {
  id: string;
  sensor_id: string;
  timestamp: string;
  value: number;
  quality: number;
  operating_load: number | null;
}

export interface Anomaly {
  id: string;
  sensor_id: string;
  asset_id: string;
  detected_at: string;
  severity: AnomalySeverity;
  anomaly_score: number;
  detection_method: string;
  description: string;
  sensor_value: number;
  expected_value: number | null;
  is_acknowledged: boolean;
}

export interface Prediction {
  id: string;
  asset_id: string;
  predicted_at: string;
  rul_days: number;
  rul_lower_bound: number | null;
  rul_upper_bound: number | null;
  confidence: number;
  failure_probability_7d: number | null;
  failure_probability_30d: number | null;
  failure_probability_90d: number | null;
  health_index: number;
  failure_mode: string | null;
  degradation_model: string | null;
}

export interface WorkOrder {
  id: string;
  asset_id: string;
  title: string;
  description: string | null;
  status: WorkOrderStatus;
  priority: WorkOrderPriority;
  maintenance_strategy: MaintenanceStrategy | null;
  assigned_to: string | null;
  scheduled_start: string | null;
  scheduled_end: string | null;
  actual_start: string | null;
  actual_end: string | null;
  estimated_cost: number | null;
  actual_cost: number | null;
  estimated_downtime_hours: number | null;
  actual_downtime_hours: number | null;
  root_cause: string | null;
  resolution: string | null;
  created_at: string;
  updated_at: string;
}

export interface SparePart {
  id: string;
  part_number: string;
  name: string;
  description: string | null;
  criticality: PartCriticality;
  quantity_on_hand: number;
  reorder_point: number;
  safety_stock: number;
  eoq: number | null;
  unit_cost: number;
  lead_time_days: number;
  supplier: string | null;
  annual_demand: number;
}

export interface AuditLogEntry {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: string | null;
  timestamp: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatResponse {
  reply: string;
  tool_calls: Record<string, unknown>[];
  predictions: Record<string, unknown>[];
  anomalies: Record<string, unknown>[];
  work_orders: Record<string, unknown>[];
}

export interface CauseNode {
  cause: string;
  probability: number;
  evidence: string[];
  children: CauseNode[];
}
