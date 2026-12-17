/**
 * API client for the Supply Chain Control Tower backend.
 */

import type {
  Disruption,
  DisruptionCreate,
  HealthResponse,
  InventoryResponse,
  PurchaseOrder,
  SimulationResult,
  SimulationScenario,
} from "../types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

/* ---- Health ------------------------------------------------------ */

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

/* ---- Disruptions ------------------------------------------------- */

export function reportDisruption(body: DisruptionCreate): Promise<Disruption> {
  return request<Disruption>("/disruptions", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function fetchDisruption(id: string): Promise<Disruption> {
  return request<Disruption>(`/disruptions/${id}`);
}

/* ---- Simulation -------------------------------------------------- */

export function runSimulation(
  scenario: SimulationScenario,
): Promise<SimulationResult> {
  return request<SimulationResult>("/simulate", {
    method: "POST",
    body: JSON.stringify(scenario),
  });
}

/* ---- Inventory --------------------------------------------------- */

export function fetchInventory(
  material: string,
  plant?: string,
): Promise<InventoryResponse> {
  const params = new URLSearchParams({ material });
  if (plant) params.set("plant", plant);
  return request<InventoryResponse>(
    `/inventory/${encodeURIComponent(material)}${plant ? `?plant=${encodeURIComponent(plant)}` : ""}`,
  );
}

/* ---- Purchase Orders --------------------------------------------- */

export interface PurchaseOrderCreate {
  supplier_id: string;
  supplier_name: string;
  lines: Array<{
    line_number: number;
    material_number: string;
    description: string;
    quantity: number;
    unit_price: number;
    currency: string;
    delivery_date: string;
    plant: string;
    storage_location: string;
  }>;
  notes: string;
  disruption_id?: string;
  auto_approve: boolean;
}

export function createPurchaseOrder(
  body: PurchaseOrderCreate,
): Promise<PurchaseOrder> {
  return request<PurchaseOrder>("/purchase-orders", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* ---- WebSocket alerts -------------------------------------------- */

export function connectAlerts(
  onMessage: (data: unknown) => void,
  onError?: (err: Event) => void,
): WebSocket {
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${window.location.host}/ws/alerts`);
  ws.onmessage = (evt) => {
    try {
      onMessage(JSON.parse(evt.data));
    } catch {
      onMessage(evt.data);
    }
  };
  ws.onerror = (evt) => onError?.(evt);
  return ws;
}
