import { useCallback } from "react";
import { AlertTriangle, Package, Truck, Factory, Activity, Globe } from "lucide-react";
import { fetchHealth } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import type { HealthResponse, Alert } from "../types";
import { AlertPriorityBadge } from "./StatusBadge";

/* ------------------------------------------------------------------ */
/* Mock data (replaced by real API calls once backend is up)          */
/* ------------------------------------------------------------------ */

const MOCK_ALERTS: Alert[] = [
  {
    id: "a1",
    title: "Typhoon approaching East China Sea",
    message: "Category 4 typhoon expected to impact Shanghai port operations in 48h.",
    priority: "critical",
    source: "weather",
    created_at: new Date().toISOString(),
    acknowledged: false,
    data: {},
  },
  {
    id: "a2",
    title: "Supplier SUP-003 delivery delay",
    message: "Vietnam facility operating at 60% capacity due to power outages.",
    priority: "warning",
    source: "supplier",
    created_at: new Date().toISOString(),
    acknowledged: false,
    data: {},
  },
  {
    id: "a3",
    title: "Customs hold on shipment SHP-1924",
    message: "Documentation issue flagged at Rotterdam customs.",
    priority: "urgent",
    source: "logistics",
    created_at: new Date().toISOString(),
    acknowledged: false,
    data: {},
  },
];

const MOCK_SUPPLIERS = [
  { name: "TechComp Taiwan", score: 0.94, region: "East Asia" },
  { name: "EuroSupply GmbH", score: 0.91, region: "Europe" },
  { name: "Alternate Mfg Co", score: 0.88, region: "Southeast Asia" },
  { name: "SecondSource Ltd", score: 0.82, region: "South Asia" },
  { name: "PacificParts Inc", score: 0.76, region: "Americas" },
];

const MOCK_WAREHOUSES = [
  { name: "Shanghai DC", capacity: 85, stock: 42_000 },
  { name: "Rotterdam Hub", capacity: 72, stock: 31_500 },
  { name: "Chicago Central", capacity: 58, stock: 27_800 },
  { name: "Singapore Depot", capacity: 91, stock: 18_200 },
];

/* ------------------------------------------------------------------ */
/* Stat Card                                                          */
/* ------------------------------------------------------------------ */

function StatCard({
  icon,
  label,
  value,
  sub,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  sub?: string;
  color: string;
}) {
  return (
    <div className="card flex items-start gap-4">
      <div className={`rounded-lg p-3 ${color}`}>{icon}</div>
      <div>
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-2xl font-bold">{value}</p>
        {sub && <p className="text-xs text-gray-400">{sub}</p>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Dashboard                                                          */
/* ------------------------------------------------------------------ */

export default function Dashboard() {
  const healthFetcher = useCallback(() => fetchHealth(), []);
  const { data: health } = usePolling<HealthResponse>(healthFetcher, 15_000);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Control Tower Dashboard</h1>
          <p className="mt-1 text-sm text-gray-500">
            Real-time supply chain monitoring and AI-driven disruption response
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              health?.status === "ok" ? "bg-green-500" : "bg-yellow-500"
            }`}
          />
          <span className="text-gray-600">
            {health ? `System ${health.status} - v${health.version}` : "Connecting..."}
          </span>
        </div>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={<AlertTriangle size={24} className="text-red-600" />}
          label="Active Disruptions"
          value={3}
          sub="1 critical, 2 moderate"
          color="bg-red-50"
        />
        <StatCard
          icon={<Activity size={24} className="text-blue-600" />}
          label="Alerts (24h)"
          value={12}
          sub="5 unacknowledged"
          color="bg-blue-50"
        />
        <StatCard
          icon={<Factory size={24} className="text-purple-600" />}
          label="Supplier Health"
          value="87%"
          sub="Avg reliability score"
          color="bg-purple-50"
        />
        <StatCard
          icon={<Truck size={24} className="text-green-600" />}
          label="Active Shipments"
          value={48}
          sub="3 delayed, 2 at customs"
          color="bg-green-50"
        />
      </div>

      {/* Live alerts + supplier health */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Alerts */}
        <div className="card">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <AlertTriangle size={18} className="text-orange-500" />
              Live Disruption Alerts
            </h2>
          </div>
          <div className="space-y-3">
            {MOCK_ALERTS.map((alert) => (
              <div
                key={alert.id}
                className="flex items-start justify-between rounded-lg border border-gray-100 p-3"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <AlertPriorityBadge priority={alert.priority} />
                    <span className="text-xs text-gray-400">{alert.source}</span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-gray-900">{alert.title}</p>
                  <p className="mt-0.5 text-xs text-gray-500">{alert.message}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Supplier health */}
        <div className="card">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <Factory size={18} className="text-purple-500" />
              Supplier Health Scores
            </h2>
          </div>
          <div className="space-y-3">
            {MOCK_SUPPLIERS.map((s) => (
              <div key={s.name} className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium">{s.name}</p>
                  <p className="text-xs text-gray-400">{s.region}</p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="h-2 w-24 overflow-hidden rounded-full bg-gray-200">
                    <div
                      className={`h-full rounded-full ${
                        s.score >= 0.9
                          ? "bg-green-500"
                          : s.score >= 0.8
                            ? "bg-yellow-500"
                            : "bg-red-500"
                      }`}
                      style={{ width: `${s.score * 100}%` }}
                    />
                  </div>
                  <span className="w-12 text-right text-sm font-medium">
                    {(s.score * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Inventory by warehouse + disruption map placeholder */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Inventory levels */}
        <div className="card">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <Package size={18} className="text-indigo-500" />
              Inventory Levels by Warehouse
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 text-left text-xs font-medium uppercase text-gray-500">
                  <th className="pb-2">Warehouse</th>
                  <th className="pb-2 text-right">Stock (units)</th>
                  <th className="pb-2 text-right">Capacity %</th>
                  <th className="pb-2 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {MOCK_WAREHOUSES.map((w) => (
                  <tr key={w.name}>
                    <td className="py-2 font-medium">{w.name}</td>
                    <td className="py-2 text-right text-gray-600">
                      {w.stock.toLocaleString()}
                    </td>
                    <td className="py-2 text-right">
                      <span
                        className={`font-medium ${
                          w.capacity >= 90
                            ? "text-red-600"
                            : w.capacity >= 75
                              ? "text-orange-600"
                              : "text-green-600"
                        }`}
                      >
                        {w.capacity}%
                      </span>
                    </td>
                    <td className="py-2 text-right">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                          w.capacity >= 90
                            ? "bg-red-100 text-red-700"
                            : w.capacity >= 75
                              ? "bg-yellow-100 text-yellow-700"
                              : "bg-green-100 text-green-700"
                        }`}
                      >
                        {w.capacity >= 90 ? "Near Full" : w.capacity >= 75 ? "High" : "Normal"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Disruption map placeholder */}
        <div className="card">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <Globe size={18} className="text-blue-500" />
              Live Disruption Map
            </h2>
          </div>
          <div className="flex h-64 items-center justify-center rounded-lg border-2 border-dashed border-gray-200 bg-gray-50">
            <div className="text-center text-gray-400">
              <Globe size={48} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm font-medium">Global disruption map</p>
              <p className="text-xs">
                Integrate Mapbox or Leaflet for live geospatial view
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* System health footer */}
      {health && (
        <div className="flex items-center gap-6 rounded-lg border border-gray-200 bg-white px-6 py-3 text-xs text-gray-500">
          <span>
            DB:{" "}
            <span className={health.database === "ok" ? "text-green-600" : "text-red-600"}>
              {health.database}
            </span>
          </span>
          <span>
            Redis:{" "}
            <span className={health.redis === "ok" ? "text-green-600" : "text-red-600"}>
              {health.redis}
            </span>
          </span>
          <span>
            Kafka:{" "}
            <span className={health.kafka === "ok" ? "text-green-600" : "text-yellow-600"}>
              {health.kafka}
            </span>
          </span>
          <span>Uptime: {Math.floor(health.uptime_seconds / 60)}m</span>
        </div>
      )}
    </div>
  );
}
