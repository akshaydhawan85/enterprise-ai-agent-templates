import React from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { PriorAuth, TurnaroundReport } from "../types";

interface DashboardData {
  authRequests: PriorAuth[];
  totalAuths: number;
  pendingCount: number;
  approvedCount: number;
  deniedCount: number;
  appealCount: number;
  turnaround: TurnaroundReport | null;
}

async function fetchDashboard(): Promise<DashboardData> {
  const [authRes, turnaroundRes] = await Promise.all([
    api.listAuthRequests(),
    api.getTurnaroundReport(),
  ]);

  const items = ((authRes as Record<string, unknown>).items || []) as PriorAuth[];
  const total = (authRes as Record<string, unknown>).total as number || 0;

  const pendingCount = items.filter(
    (a) => a.status === "draft" || a.status === "submitted" || a.status === "in_review"
  ).length;
  const approvedCount = items.filter((a) => a.status === "approved").length;
  const deniedCount = items.filter((a) => a.status === "denied").length;
  const appealCount = items.filter((a) => a.status === "appeal").length;

  return {
    authRequests: items,
    totalAuths: total,
    pendingCount,
    approvedCount,
    deniedCount,
    appealCount,
    turnaround: turnaroundRes as TurnaroundReport,
  };
}

interface Props {
  onViewAuth: (authId: string) => void;
}

export default function Dashboard({ onViewAuth }: Props) {
  const { data, loading, error } = usePolling(fetchDashboard, 15_000);

  if (loading) {
    return <div className="text-gray-400">Loading dashboard...</div>;
  }

  if (error) {
    return (
      <div className="bg-gray-800 rounded p-6">
        <h2 className="text-xl font-bold mb-2">Prior Auth Dashboard</h2>
        <p className="text-gray-400">
          Connect the backend API to see live data. Start the FastAPI server on port 8000.
        </p>
        <div className="grid grid-cols-4 gap-4 mt-6">
          <StatCard label="Pending Auths" value="--" color="bg-blue-600" />
          <StatCard label="Approved" value="--" color="bg-green-600" />
          <StatCard label="Denied" value="--" color="bg-red-600" />
          <StatCard label="SLA Compliance" value="--" color="bg-purple-600" />
        </div>
      </div>
    );
  }

  if (!data) return null;

  const slaRate = data.turnaround ? `${data.turnaround.sla_compliance_rate.toFixed(1)}%` : "--";
  const avgHours = data.turnaround ? `${data.turnaround.avg_turnaround_hours.toFixed(1)}h` : "--";

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Prior Authorization Dashboard</h2>

      {/* Summary Cards */}
      <div className="grid grid-cols-5 gap-4 mb-8">
        <StatCard
          label="Total Requests"
          value={String(data.totalAuths)}
          color="bg-gray-700"
        />
        <StatCard
          label="Pending"
          value={String(data.pendingCount)}
          color="bg-blue-600"
          sub="Draft / Submitted / In Review"
        />
        <StatCard
          label="Approved"
          value={String(data.approvedCount)}
          color="bg-green-600"
        />
        <StatCard
          label="Denied"
          value={String(data.deniedCount)}
          color="bg-red-600"
          sub={`${data.appealCount} on appeal`}
        />
        <StatCard
          label="SLA Compliance"
          value={slaRate}
          color="bg-purple-600"
          sub={`Avg ${avgHours} turnaround`}
        />
      </div>

      {/* Status Distribution + Turnaround */}
      <div className="grid grid-cols-2 gap-6 mb-8">
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Auth Requests by Status</h3>
          <div className="space-y-3">
            {(["draft", "submitted", "in_review", "approved", "denied", "appeal"] as const).map((status) => {
              const count = data.authRequests.filter((a) => a.status === status).length;
              const max = Math.max(data.totalAuths, 1);
              const pct = Math.round((count / max) * 100);
              return (
                <div key={status} className="flex items-center gap-3">
                  <div className="w-24">
                    <StatusBadge type="auth" value={status} />
                  </div>
                  <div className="flex-1 bg-gray-700 rounded-full h-4 overflow-hidden">
                    <div
                      className={`h-full rounded-full animate-progress ${
                        status === "approved"
                          ? "bg-green-500"
                          : status === "denied"
                          ? "bg-red-500"
                          : status === "appeal"
                          ? "bg-purple-500"
                          : status === "submitted"
                          ? "bg-blue-500"
                          : status === "in_review"
                          ? "bg-yellow-500"
                          : "bg-gray-500"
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
          <h3 className="text-lg font-semibold mb-4">Turnaround Metrics</h3>
          {data.turnaround ? (
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <span className="text-gray-300">Total Tracked</span>
                <span className="text-2xl font-bold">{data.turnaround.total_requests}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-gray-300">Within SLA</span>
                <span className="text-2xl font-bold text-green-400">{data.turnaround.within_sla}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-gray-300">Outside SLA</span>
                <span className="text-2xl font-bold text-red-400">{data.turnaround.outside_sla}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-gray-300">Compliance Rate</span>
                <span className="text-2xl font-bold text-purple-400">
                  {data.turnaround.sla_compliance_rate.toFixed(1)}%
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-gray-300">Avg Turnaround</span>
                <span className="text-2xl font-bold">
                  {data.turnaround.avg_turnaround_hours.toFixed(1)}h
                </span>
              </div>
            </div>
          ) : (
            <p className="text-gray-400 text-sm">No turnaround data available yet.</p>
          )}
        </div>
      </div>

      {/* Recent Auth Requests Table */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Recent Auth Requests</h3>
        {data.authRequests.length === 0 ? (
          <p className="text-gray-400 text-sm">
            No auth requests yet. Create one from the sidebar.
          </p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Patient</th>
                <th className="text-left py-2">Payer</th>
                <th className="text-left py-2">Service</th>
                <th className="text-left py-2">Urgency</th>
                <th className="text-left py-2">Status</th>
                <th className="text-left py-2">MN Score</th>
                <th className="text-left py-2">Created</th>
                <th className="text-left py-2"></th>
              </tr>
            </thead>
            <tbody>
              {data.authRequests.map((auth) => (
                <tr
                  key={auth.id}
                  className="border-b border-gray-700/50 hover:bg-gray-700/30 cursor-pointer"
                  onClick={() => onViewAuth(auth.id)}
                >
                  <td className="py-2 font-medium">{auth.patient_name}</td>
                  <td className="py-2 text-gray-300">{auth.payer_name}</td>
                  <td className="py-2 text-gray-300">{auth.service_type.replace(/_/g, " ")}</td>
                  <td className="py-2">
                    <StatusBadge type="urgency" value={auth.urgency} />
                  </td>
                  <td className="py-2">
                    <StatusBadge type="auth" value={auth.status} />
                  </td>
                  <td className="py-2">
                    {auth.medical_necessity_score != null ? (
                      <StatusBadge type="mn-score" value={String(auth.medical_necessity_score)} />
                    ) : (
                      <span className="text-gray-500">--</span>
                    )}
                  </td>
                  <td className="py-2 text-gray-400">
                    {new Date(auth.created_at).toLocaleDateString()}
                  </td>
                  <td className="py-2">
                    <button className="text-clinical-500 hover:underline text-xs">
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  color,
  sub,
}: {
  label: string;
  value: string;
  color: string;
  sub?: string;
}) {
  return (
    <div className={`${color} rounded-lg p-4`}>
      <div className="text-3xl font-bold">{value}</div>
      <div className="text-sm font-medium mt-1 opacity-90">{label}</div>
      {sub && <div className="text-xs mt-1 opacity-70">{sub}</div>}
    </div>
  );
}
