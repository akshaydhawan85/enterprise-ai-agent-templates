import React from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { Alert } from "../types";

interface DashboardData {
  alertsByRisk: Record<string, number>;
  pendingCases: number;
  sarsFiled: number;
  totalScreenings: number;
  recentAlerts: Alert[];
}

async function fetchDashboard(): Promise<DashboardData> {
  const [alertsRes, casesRes, sarsRes, screeningsRes] = await Promise.all([
    api.listAlerts(),
    api.listCases(),
    api.listSARs(),
    api.listScreenings(),
  ]);

  const alerts = ((alertsRes as Record<string, unknown>).items || []) as Alert[];
  const cases = ((casesRes as Record<string, unknown>).items || []) as Record<string, unknown>[];
  const sars = ((sarsRes as Record<string, unknown>).items || []) as Record<string, unknown>[];

  const alertsByRisk: Record<string, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  const newAlerts = alerts.filter((a) => a.status === "new");
  for (const a of newAlerts) {
    alertsByRisk[a.risk_level] = (alertsByRisk[a.risk_level] || 0) + 1;
  }

  const pendingCases = cases.filter(
    (c) => c.status === "new" || c.status === "investigating"
  ).length;

  const sarsFiled = sars.filter((s) => s.status === "filed").length;

  return {
    alertsByRisk,
    pendingCases,
    sarsFiled,
    totalScreenings: (screeningsRes as Record<string, unknown>).total as number || 0,
    recentAlerts: alerts.slice(0, 10),
  };
}

export default function Dashboard() {
  const { data, loading, error } = usePolling(fetchDashboard, 15_000);

  if (loading) {
    return <div className="text-gray-400">Loading dashboard...</div>;
  }

  if (error) {
    return (
      <div className="bg-gray-800 rounded p-6">
        <h2 className="text-xl font-bold mb-2">Dashboard</h2>
        <p className="text-gray-400">
          Connect the backend API to see live data. Start the FastAPI server on port 8000.
        </p>
        <div className="grid grid-cols-4 gap-4 mt-6">
          <StatCard label="Critical Alerts" value="--" color="bg-red-700" />
          <StatCard label="Pending Cases" value="--" color="bg-orange-600" />
          <StatCard label="SARs Filed" value="--" color="bg-purple-600" />
          <StatCard label="Total Screenings" value="--" color="bg-blue-600" />
        </div>
      </div>
    );
  }

  if (!data) return null;

  const totalNewAlerts = Object.values(data.alertsByRisk).reduce((a, b) => a + b, 0);

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Compliance Dashboard</h2>

      {/* Summary Cards */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        <StatCard
          label="New Alerts"
          value={String(totalNewAlerts)}
          color="bg-red-700"
          sub={`${data.alertsByRisk.critical} critical`}
        />
        <StatCard
          label="Pending Cases"
          value={String(data.pendingCases)}
          color="bg-orange-600"
        />
        <StatCard
          label="SARs Filed"
          value={String(data.sarsFiled)}
          color="bg-purple-600"
          sub="This period"
        />
        <StatCard
          label="Total Screenings"
          value={String(data.totalScreenings)}
          color="bg-blue-600"
        />
      </div>

      {/* Alert Distribution */}
      <div className="grid grid-cols-2 gap-6 mb-8">
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Alerts by Risk Level</h3>
          <div className="space-y-3">
            {(["critical", "high", "medium", "low"] as const).map((level) => {
              const count = data.alertsByRisk[level] || 0;
              const max = Math.max(...Object.values(data.alertsByRisk), 1);
              const pct = Math.round((count / max) * 100);
              return (
                <div key={level} className="flex items-center gap-3">
                  <StatusBadge type="risk" value={level} />
                  <div className="flex-1 bg-gray-700 rounded-full h-4 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        level === "critical"
                          ? "bg-red-600"
                          : level === "high"
                          ? "bg-red-500"
                          : level === "medium"
                          ? "bg-yellow-500"
                          : "bg-green-500"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="text-sm font-mono w-8 text-right">{count}</span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Screening Volume</h3>
          <div className="text-4xl font-bold text-compliance-500">{data.totalScreenings}</div>
          <p className="text-sm text-gray-400 mt-2">Total screenings processed</p>
          <div className="mt-4 space-y-2 text-sm text-gray-300">
            <div className="flex justify-between">
              <span>Completed</span>
              <span>{data.totalScreenings}</span>
            </div>
            <div className="flex justify-between">
              <span>Alerts Generated</span>
              <span>{totalNewAlerts}</span>
            </div>
            <div className="flex justify-between">
              <span>Cases Opened</span>
              <span>{data.pendingCases}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Alerts */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Recent Alerts</h3>
        {data.recentAlerts.length === 0 ? (
          <p className="text-gray-400 text-sm">No alerts yet. Submit a screening to generate alerts.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Customer</th>
                <th className="text-left py-2">Risk</th>
                <th className="text-left py-2">Score</th>
                <th className="text-left py-2">Type</th>
                <th className="text-left py-2">Status</th>
                <th className="text-left py-2">Created</th>
              </tr>
            </thead>
            <tbody>
              {data.recentAlerts.map((alert) => (
                <tr key={alert.id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                  <td className="py-2 font-medium">{alert.customer_name}</td>
                  <td className="py-2"><StatusBadge type="risk" value={alert.risk_level} /></td>
                  <td className="py-2 font-mono">{alert.risk_score}</td>
                  <td className="py-2 text-gray-300">{alert.alert_type.replace(/_/g, " ")}</td>
                  <td className="py-2"><StatusBadge type="alert" value={alert.status} /></td>
                  <td className="py-2 text-gray-400">{new Date(alert.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function StatCard({ label, value, color, sub }: { label: string; value: string; color: string; sub?: string }) {
  return (
    <div className={`${color} rounded-lg p-4`}>
      <div className="text-3xl font-bold">{value}</div>
      <div className="text-sm font-medium mt-1 opacity-90">{label}</div>
      {sub && <div className="text-xs mt-1 opacity-70">{sub}</div>}
    </div>
  );
}
