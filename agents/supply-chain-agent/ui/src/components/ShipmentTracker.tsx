import { Truck, MapPin } from "lucide-react";
import { ShipmentStatusBadge } from "./StatusBadge";
import type { ShipmentStatus } from "../types";

/* ------------------------------------------------------------------ */
/* Mock shipment data                                                 */
/* ------------------------------------------------------------------ */

interface ShipmentRow {
  id: string;
  tracking_number: string;
  carrier: string;
  carrier_service: string;
  status: ShipmentStatus;
  origin: string;
  destination: string;
  estimated_arrival: string;
  actual_departure: string;
  weight_kg: number;
  po_number: string;
  materials: string[];
  delay_days: number;
  reroute_suggestion: string | null;
  events: Array<{ timestamp: string; location: string; description: string }>;
}

const SHIPMENTS: ShipmentRow[] = [
  {
    id: "SHP-001",
    tracking_number: "DHL-78234918",
    carrier: "DHL",
    carrier_service: "Express Worldwide",
    status: "in_transit",
    origin: "Shanghai, CN",
    destination: "Rotterdam, NL",
    estimated_arrival: "2024-12-18",
    actual_departure: "2024-12-05",
    weight_kg: 2400,
    po_number: "PO-2024-1842",
    materials: ["MAT-100", "MAT-200"],
    delay_days: 3,
    reroute_suggestion: "Consider transshipment via Busan to avoid Shanghai port congestion (+2 days, +$2,400)",
    events: [
      { timestamp: "2024-12-05 08:00", location: "Shanghai", description: "Shipment picked up" },
      { timestamp: "2024-12-06 14:30", location: "Shanghai Port", description: "Cleared export customs" },
      { timestamp: "2024-12-08 09:15", location: "East China Sea", description: "In transit - vessel MV Harmony" },
    ],
  },
  {
    id: "SHP-002",
    tracking_number: "MSK-MSKU9312850",
    carrier: "Maersk",
    carrier_service: "Ocean FCL",
    status: "at_port",
    origin: "Ningbo, CN",
    destination: "Los Angeles, US",
    estimated_arrival: "2024-12-22",
    actual_departure: "2024-12-02",
    weight_kg: 18500,
    po_number: "PO-2024-1838",
    materials: ["MAT-300", "MAT-400", "MAT-500"],
    delay_days: 0,
    reroute_suggestion: null,
    events: [
      { timestamp: "2024-12-02 06:00", location: "Ningbo", description: "Container loaded" },
      { timestamp: "2024-12-03 22:00", location: "Ningbo Port", description: "Vessel departed" },
      { timestamp: "2024-12-10 11:00", location: "Busan, KR", description: "Transshipment stop" },
    ],
  },
  {
    id: "SHP-003",
    tracking_number: "FDX-794644790323",
    carrier: "FedEx",
    carrier_service: "International Priority",
    status: "customs",
    origin: "Frankfurt, DE",
    destination: "Chicago, US",
    estimated_arrival: "2024-12-13",
    actual_departure: "2024-12-10",
    weight_kg: 340,
    po_number: "PO-2024-1845",
    materials: ["MAT-500"],
    delay_days: 1,
    reroute_suggestion: null,
    events: [
      { timestamp: "2024-12-10 16:00", location: "Frankfurt", description: "Picked up" },
      { timestamp: "2024-12-11 04:30", location: "Frankfurt Airport", description: "Departed on flight" },
      { timestamp: "2024-12-11 14:00", location: "Chicago ORD", description: "Arrived at customs" },
    ],
  },
  {
    id: "SHP-004",
    tracking_number: "DHL-89345012",
    carrier: "DHL",
    carrier_service: "Express",
    status: "out_for_delivery",
    origin: "Ho Chi Minh City, VN",
    destination: "Singapore, SG",
    estimated_arrival: "2024-12-12",
    actual_departure: "2024-12-09",
    weight_kg: 890,
    po_number: "PO-2024-1847",
    materials: ["MAT-200", "MAT-400"],
    delay_days: 0,
    reroute_suggestion: null,
    events: [
      { timestamp: "2024-12-09 07:00", location: "Ho Chi Minh City", description: "Shipment picked up" },
      { timestamp: "2024-12-10 18:00", location: "Singapore", description: "Arrived at hub" },
      { timestamp: "2024-12-12 08:00", location: "Singapore", description: "Out for delivery" },
    ],
  },
  {
    id: "SHP-005",
    tracking_number: "MSK-TEMU4589120",
    carrier: "Maersk",
    carrier_service: "Ocean FCL",
    status: "exception",
    origin: "Mumbai, IN",
    destination: "Rotterdam, NL",
    estimated_arrival: "2024-12-25",
    actual_departure: "2024-12-01",
    weight_kg: 22000,
    po_number: "PO-2024-1835",
    materials: ["MAT-600", "MAT-700"],
    delay_days: 5,
    reroute_suggestion: "Vessel diverted due to Red Sea disruption. Alternative via Cape of Good Hope (+8 days, +$4,200). Consider air freight for critical items.",
    events: [
      { timestamp: "2024-12-01 10:00", location: "Mumbai", description: "Container loaded" },
      { timestamp: "2024-12-05 08:00", location: "Arabian Sea", description: "In transit" },
      { timestamp: "2024-12-08 15:00", location: "Gulf of Aden", description: "EXCEPTION: Vessel diverted due to security alert" },
    ],
  },
  {
    id: "SHP-006",
    tracking_number: "FDX-200199283844",
    carrier: "FedEx",
    carrier_service: "Economy",
    status: "delivered",
    origin: "Osaka, JP",
    destination: "Singapore, SG",
    estimated_arrival: "2024-12-10",
    actual_departure: "2024-12-06",
    weight_kg: 150,
    po_number: "PO-2024-1840",
    materials: ["MAT-900"],
    delay_days: 0,
    reroute_suggestion: null,
    events: [
      { timestamp: "2024-12-06 09:00", location: "Osaka", description: "Picked up" },
      { timestamp: "2024-12-07 22:00", location: "Osaka KIX", description: "In transit" },
      { timestamp: "2024-12-10 10:30", location: "Singapore", description: "Delivered - signed by: warehouse ops" },
    ],
  },
];

/* ------------------------------------------------------------------ */
/* Shipment detail card                                               */
/* ------------------------------------------------------------------ */

function ShipmentCard({ s }: { s: ShipmentRow }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold">{s.tracking_number}</span>
            <ShipmentStatusBadge status={s.status} />
          </div>
          <p className="text-xs text-gray-500">
            {s.carrier} {s.carrier_service} | {s.weight_kg.toLocaleString()} kg | PO: {s.po_number}
          </p>
        </div>
        {s.delay_days > 0 && (
          <span className="inline-flex rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-700">
            +{s.delay_days}d delay
          </span>
        )}
      </div>

      {/* Route */}
      <div className="mt-3 flex items-center gap-2 text-sm text-gray-600">
        <MapPin size={14} className="text-green-500" />
        <span>{s.origin}</span>
        <span className="text-gray-300">&rarr;</span>
        <MapPin size={14} className="text-red-500" />
        <span>{s.destination}</span>
        <span className="ml-auto text-xs text-gray-400">ETA: {s.estimated_arrival}</span>
      </div>

      {/* Materials */}
      <div className="mt-2 flex flex-wrap gap-1">
        {s.materials.map((m) => (
          <span key={m} className="rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
            {m}
          </span>
        ))}
      </div>

      {/* Reroute suggestion */}
      {s.reroute_suggestion && (
        <div className="mt-3 rounded-lg border border-orange-200 bg-orange-50 p-2 text-xs text-orange-800">
          <span className="font-medium">Rerouting suggestion:</span> {s.reroute_suggestion}
        </div>
      )}

      {/* Timeline */}
      <div className="mt-3 border-t border-gray-100 pt-2">
        <p className="text-xs font-medium text-gray-500">Tracking Events</p>
        <div className="mt-1 space-y-1">
          {s.events.map((e, i) => (
            <div key={i} className="flex gap-2 text-xs">
              <span className="w-28 shrink-0 text-gray-400">{e.timestamp}</span>
              <span className="w-24 shrink-0 font-medium text-gray-600">{e.location}</span>
              <span className="text-gray-500">{e.description}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Main component                                                     */
/* ------------------------------------------------------------------ */

export default function ShipmentTracker() {
  const delayed = SHIPMENTS.filter((s) => s.delay_days > 0);
  const exceptions = SHIPMENTS.filter((s) => s.status === "exception");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Shipment Tracker</h1>
        <p className="mt-1 text-sm text-gray-500">
          Active shipments, carrier status, ETAs, delays, and rerouting suggestions
        </p>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        <div className="card text-center">
          <p className="text-2xl font-bold">{SHIPMENTS.length}</p>
          <p className="text-xs text-gray-500">Total Shipments</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-indigo-600">
            {SHIPMENTS.filter((s) => s.status === "in_transit").length}
          </p>
          <p className="text-xs text-gray-500">In Transit</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-yellow-600">
            {SHIPMENTS.filter((s) => s.status === "customs" || s.status === "at_port").length}
          </p>
          <p className="text-xs text-gray-500">At Port/Customs</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-orange-600">{delayed.length}</p>
          <p className="text-xs text-gray-500">Delayed</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-red-600">{exceptions.length}</p>
          <p className="text-xs text-gray-500">Exceptions</p>
        </div>
      </div>

      {/* Shipment cards */}
      <div className="card">
        <div className="card-header">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Truck size={18} className="text-blue-500" />
            Active Shipments
          </h2>
        </div>
        <div className="space-y-4">
          {SHIPMENTS.map((s) => (
            <ShipmentCard key={s.id} s={s} />
          ))}
        </div>
      </div>
    </div>
  );
}
