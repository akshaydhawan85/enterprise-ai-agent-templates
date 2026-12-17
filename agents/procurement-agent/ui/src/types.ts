/* Shared TypeScript types for the Procurement AI Agent UI. */

export type UserRole = "cpo" | "category_manager" | "buyer" | "requisitioner" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  department?: string;
  is_active: boolean;
}

export type VendorClassification = "strategic" | "preferred" | "approved" | "conditional" | "not_approved";
export type RiskLevel = "critical" | "high" | "medium" | "low" | "minimal";

export interface Vendor {
  id: string;
  name: string;
  legal_entity?: string;
  country?: string;
  city?: string;
  industry?: string;
  annual_revenue?: number;
  quality_score: number;
  on_time_delivery_rate: number;
  altman_z_score?: number;
  esg_score: number;
  classification?: VendorClassification;
  composite_score: number;
  risk_level?: RiskLevel;
  is_active: boolean;
  created_at: string;
}

export interface VendorEvaluation {
  vendor_id: string;
  vendor_name: string;
  quality_score: number;
  cost_score: number;
  delivery_score: number;
  risk_score: number;
  esg_score: number;
  composite_score: number;
  classification: VendorClassification;
  strengths: string[];
  improvement_areas: string[];
  recommendation: string;
}

export type SpendCategory =
  | "direct_materials" | "indirect_materials" | "it_hardware" | "it_software"
  | "professional_services" | "facilities" | "logistics" | "mro" | "capex" | "other";

export type RFPStatus = "draft" | "published" | "responses_received" | "evaluation" | "awarded" | "closed";

export interface RFP {
  id: string;
  title: string;
  description?: string;
  category: SpendCategory;
  business_unit?: string;
  budget_min?: number;
  budget_max?: number;
  status: RFPStatus;
  response_deadline?: string;
  created_at: string;
}

export interface Proposal {
  id: string;
  rfp_id: string;
  vendor_id: string;
  total_price: number;
  unit_price?: number;
  technical_score?: number;
  commercial_score?: number;
  compliance_score?: number;
  overall_score?: number;
  status: string;
  strengths?: string[];
  weaknesses?: string[];
  submitted_at: string;
}

export type POStatus = "draft" | "pending_approval" | "approved" | "sent" | "acknowledged" | "partially_received" | "received" | "invoiced" | "closed" | "cancelled";

export interface PurchaseOrder {
  id: string;
  po_number: string;
  vendor_id: string;
  line_items: LineItem[];
  subtotal: number;
  tax_amount: number;
  shipping_cost: number;
  total_amount: number;
  status: POStatus;
  category?: SpendCategory;
  business_unit?: string;
  is_blanket_order: boolean;
  created_at: string;
}

export interface LineItem {
  description: string;
  quantity: number;
  unit_price: number;
  total: number;
}

export interface SpendAnalytics {
  total_spend: number;
  spend_by_category: Record<string, number>;
  spend_by_vendor: Record<string, number>;
  spend_by_business_unit: Record<string, number>;
  maverick_spend: number;
  maverick_spend_pct: number;
  tail_spend: number;
  tail_spend_pct: number;
  spend_under_management: number;
  spend_under_management_pct: number;
  savings_opportunities: SavingsOpportunity[];
}

export interface SavingsOpportunity {
  type: string;
  description: string;
  category: string;
  estimated_savings: number;
  confidence: string;
}

export interface RiskAssessment {
  vendor_id: string;
  vendor_name: string;
  financial_risk: RiskDimension;
  geopolitical_risk: RiskDimension;
  concentration_risk: RiskDimension;
  operational_risk: RiskDimension;
  esg_risk: RiskDimension;
  composite_score: number;
  risk_level: RiskLevel;
  mitigation_plan: string[];
}

export interface RiskDimension {
  score: number;
  level: RiskLevel;
  factors: Record<string, unknown>[];
  mitigation: string[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AuditEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  details?: string;
  created_at: string;
}
