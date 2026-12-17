/* ------------------------------------------------------------------ */
/* TypeScript types mirroring models/schemas.py                       */
/* ------------------------------------------------------------------ */

export type DisruptionType =
  | "weather"
  | "geopolitical"
  | "supplier_failure"
  | "logistics_delay"
  | "quality_issue"
  | "demand_spike"
  | "port_congestion"
  | "raw_material_shortage";

export type Severity = 1 | 2 | 3 | 4 | 5;

export type DisruptionStatus =
  | "reported"
  | "analysing"
  | "response_planned"
  | "mitigating"
  | "resolved";

export type POStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "sent"
  | "acknowledged"
  | "partially_received"
  | "received"
  | "cancelled";

export type ShipmentStatus =
  | "booked"
  | "picked_up"
  | "in_transit"
  | "at_port"
  | "customs"
  | "out_for_delivery"
  | "delivered"
  | "exception";

export type AlertPriority = "info" | "warning" | "urgent" | "critical";

/* ---- Core models ------------------------------------------------- */

export interface Supplier {
  id: string;
  name: string;
  country: string;
  region: string;
  tier: number;
  reliability_score: number;
  lead_time_days: number;
  materials: string[];
  contact_email?: string;
  is_active: boolean;
  last_assessment?: string;
}

export interface InventoryPosition {
  material_id: string;
  material_number: string;
  description: string;
  plant: string;
  storage_location: string;
  unrestricted_stock: number;
  in_quality: number;
  blocked: number;
  in_transit: number;
  on_order: number;
  safety_stock: number;
  reorder_point: number;
  unit_of_measure: string;
  last_updated: string;
  days_of_supply?: number;
}

export interface PurchaseOrderLine {
  line_number: number;
  material_number: string;
  description: string;
  quantity: number;
  unit_price: number;
  currency: string;
  delivery_date: string;
  plant: string;
  storage_location: string;
}

export interface PurchaseOrder {
  id: string;
  po_number?: string;
  supplier_id: string;
  supplier_name: string;
  status: POStatus;
  lines: PurchaseOrderLine[];
  total_value: number;
  currency: string;
  created_at: string;
  approved_at?: string;
  approved_by?: string;
  notes: string;
  disruption_id?: string;
}

export interface ShipmentEvent {
  timestamp: string;
  location: string;
  status: string;
  description: string;
}

export interface Shipment {
  id: string;
  tracking_number: string;
  carrier: string;
  carrier_service: string;
  status: ShipmentStatus;
  origin: string;
  destination: string;
  estimated_departure?: string;
  estimated_arrival?: string;
  actual_departure?: string;
  actual_arrival?: string;
  weight_kg: number;
  events: ShipmentEvent[];
  po_number?: string;
  material_numbers: string[];
}

/* ---- Disruption -------------------------------------------------- */

export interface ResponseAction {
  id: string;
  action_type: string;
  description: string;
  assigned_to?: string;
  priority: number;
  status: string;
  estimated_cost?: number;
  created_at: string;
}

export interface ResponsePlan {
  actions: ResponseAction[];
  total_estimated_cost: number;
  recommended_by: string;
  confidence_score: number;
  created_at: string;
}

export interface DisruptionCreate {
  title: string;
  description: string;
  disruption_type: DisruptionType;
  region: string;
  affected_suppliers: string[];
  affected_materials: string[];
  reported_by: string;
}

export interface Disruption {
  id: string;
  title: string;
  description: string;
  disruption_type: DisruptionType;
  severity: Severity;
  status: DisruptionStatus;
  region: string;
  affected_suppliers: string[];
  affected_materials: string[];
  response_plan?: ResponsePlan;
  reported_at: string;
  resolved_at?: string;
  reported_by: string;
  analyst_notes: string;
}

/* ---- Simulation -------------------------------------------------- */

export interface SimulationScenario {
  name: string;
  description: string;
  disruption_type?: DisruptionType;
  affected_suppliers: string[];
  affected_materials: string[];
  lead_time_increase_pct: number;
  demand_change_pct: number;
  supplier_reliability_override?: number;
  duration_days: number;
  iterations: number;
}

export interface ConfidenceInterval {
  mean: number;
  median: number;
  std_dev: number;
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  min_value: number;
  max_value: number;
}

export interface SimulationResult {
  id: string;
  scenario: SimulationScenario;
  stockout_probability: ConfidenceInterval;
  days_of_supply: ConfidenceInterval;
  cost_impact: ConfidenceInterval;
  delivery_delay_days: ConfidenceInterval;
  iterations_run: number;
  runtime_seconds: number;
  created_at: string;
  recommendations: string[];
}

/* ---- Alert ------------------------------------------------------- */

export interface Alert {
  id: string;
  title: string;
  message: string;
  priority: AlertPriority;
  source: string;
  disruption_id?: string;
  data: Record<string, unknown>;
  created_at: string;
  acknowledged: boolean;
  acknowledged_by?: string;
}

/* ---- Health ------------------------------------------------------ */

export interface HealthResponse {
  status: string;
  version: string;
  uptime_seconds: number;
  database: string;
  redis: string;
  kafka: string;
}

/* ---- Inventory API response -------------------------------------- */

export interface InventoryResponse {
  material: string;
  plant: string | null;
  total_unrestricted_stock: number;
  positions: Array<{
    material_number: string;
    plant: string;
    storage_location: string;
    unrestricted_stock: number;
    unit: string;
  }>;
  pipeline: {
    in_transit: number;
    on_order: number;
    expected_receipts_7d: number;
    expected_receipts_30d: number;
  };
}

/* ---- Navigation -------------------------------------------------- */

export type View =
  | "dashboard"
  | "disruption"
  | "analysis"
  | "simulation"
  | "suppliers"
  | "inventory"
  | "shipments";
