import React from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import type { TurnaroundReport } from "../types";

async function fetchReport(): Promise<TurnaroundReport> {
  const res = await api.getTurnaroundReport();
  return res as unknown as TurnaroundReport;
}

export default function TurnaroundDashboard() {
  const { data, loading, error } = usePolling(fetchReport, 30_000);

  if (loading) return <div className="text-gray-400">Loading turnaround report...</div>;

  if (error) {
    return (
      <div className="bg-gray-800 rounded p-6">
        <h2 className="text-xl font-bold mb-2">Turnaround SLA Dashboard</h2>
        <p className="text-gray-400">
          Connect the backend API to see SLA compliance data.
        </p>
      </div>
    );
  }

  if (!data) return null;

  const complianceColor =
    data.sla_compliance_rate >= 90
      ? "text-green-400"
      : data.sla_compliance_rate >= 70
      ? "text-yellow-400"
      : "text-red-400";

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Turnaround SLA Dashboard</h2>

      {/* Summary Cards */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        <div className="bg-gray-800 rounded-lg p-5">
          <div className="text-3xl font-bold">{data.total_requests}</div>
          <div className="text-sm text-gray-400 mt-1">Total Tracked</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-5">
          <div className="text-3xl font-bold text-green-400">{data.within_sla}</div>
          <div className="text-sm text-gray-400 mt-1">Within SLA</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-5">
          <div className="text-3xl font-bold text-red-400">{data.outside_sla}</div>
          <div className="text-sm text-gray-400 mt-1">Outside SLA</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-5">
          <div className={`text-3xl font-bold ${complianceColor}`}>
            {data.sla_compliance_rate.toFixed(1)}%
          </div>
          <div className="text-sm text-gray-400 mt-1">Compliance Rate</div>
        </div>
      </div>

      {/* Compliance Bar */}
      <div className="bg-gray-800 rounded-lg p-6 mb-8">
        <h3 className="text-lg font-semibold mb-4">Overall SLA Compliance</h3>
        <div className="relative h-8 bg-gray-700 rounded-full overflow-hidden">
          <div
            className={`absolute left-0 top-0 h-full rounded-full animate-progress ${
              data.sla_compliance_rate >= 90
                ? "bg-green-500"
                : data.sla_compliance_rate >= 70
                ? "bg-yellow-500"
                : "bg-red-500"
            }`}
            style={{ width: `${Math.min(data.sla_compliance_rate, 100)}%` }}
          />
          <div className="absolute inset-0 flex items-center justify-center text-sm font-bold">
            {data.sla_compliance_rate.toFixed(1)}%
          </div>
        </div>
        <div className="flex justify-between text-xs text-gray-500 mt-2">
          <span>0%</span>
          <span>Target: 90%</span>
          <span>100%</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* By Urgency */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">By Urgency Level</h3>
          {Object.keys(data.by_urgency).length === 0 ? (
            <p className="text-gray-400 text-sm">No urgency data available.</p>
          ) : (
            <div className="space-y-4">
              {Object.entries(data.by_urgency).map(([urgency, stats]) => {
                const compliance =
                  stats.total > 0
                    ? ((stats.within_sla / stats.total) * 100).toFixed(1)
                    : "0.0";
                return (
                  <div key={urgency} className="bg-gray-900 rounded p-4">
                    <div className="flex justify-between items-center mb-2">
                      <span
                        className={`text-sm font-bold uppercase ${
                          urgency === "urgent"
                            ? "text-red-400"
                            : urgency === "standard"
                            ? "text-blue-400"
                            : "text-gray-400"
                        }`}
                      >
                        {urgency}
                      </span>
                      <span className="text-xs text-gray-500">
                        SLA: {stats.sla_hours}h
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-2 text-center text-xs">
                      <div>
                        <div className="text-lg font-bold">{stats.total}</div>
                        <div className="text-gray-500">Total</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold text-green-400">{stats.within_sla}</div>
                        <div className="text-gray-500">In SLA</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold text-red-400">{stats.outside_sla}</div>
                        <div className="text-gray-500">Over SLA</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold">{compliance}%</div>
                        <div className="text-gray-500">Rate</div>
                      </div>
                    </div>
                    {stats.avg_hours > 0 && (
                      <div className="text-xs text-gray-500 mt-2 text-right">
                        Avg: {stats.avg_hours.toFixed(1)}h
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* By Payer */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">By Payer</h3>
          {Object.keys(data.by_payer).length === 0 ? (
            <p className="text-gray-400 text-sm">No payer data available.</p>
          ) : (
            <div className="space-y-4">
              {Object.entries(data.by_payer).map(([payerId, stats]) => {
                const compliance =
                  stats.total > 0
                    ? ((stats.within_sla / stats.total) * 100).toFixed(1)
                    : "0.0";
                return (
                  <div key={payerId} className="bg-gray-900 rounded p-4">
                    <div className="flex justify-between items-center mb-2">
                      <span className="text-sm font-bold text-white">
                        {stats.payer_name}
                      </span>
                      <span className="text-xs text-gray-500 font-mono">{payerId}</span>
                    </div>
                    <div className="grid grid-cols-4 gap-2 text-center text-xs">
                      <div>
                        <div className="text-lg font-bold">{stats.total}</div>
                        <div className="text-gray-500">Total</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold text-green-400">{stats.within_sla}</div>
                        <div className="text-gray-500">In SLA</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold text-red-400">{stats.outside_sla}</div>
                        <div className="text-gray-500">Over SLA</div>
                      </div>
                      <div>
                        <div className="text-lg font-bold">{compliance}%</div>
                        <div className="text-gray-500">Rate</div>
                      </div>
                    </div>
                    {stats.avg_hours > 0 && (
                      <div className="text-xs text-gray-500 mt-2 text-right">
                        Avg: {stats.avg_hours.toFixed(1)}h
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Average Turnaround */}
      <div className="mt-6 bg-gray-800 rounded-lg p-6 text-center">
        <div className="text-sm text-gray-400 mb-2">Average Turnaround Time</div>
        <div className="text-4xl font-bold">
          {data.avg_turnaround_hours.toFixed(1)}
          <span className="text-lg text-gray-400 ml-1">hours</span>
        </div>
        <div className="text-sm text-gray-500 mt-1">
          {(data.avg_turnaround_hours / 24).toFixed(1)} days
        </div>
      </div>
    </div>
  );
}
