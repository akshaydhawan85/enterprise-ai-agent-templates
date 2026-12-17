import React, { useEffect, useState } from "react";
import { fetchGridStatus } from "../api";
import type { GridStatus } from "../types";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  normal: "text-green-400",
  watch: "text-yellow-400",
  warning: "text-orange-400",
  emergency: "text-red-400",
  restorative: "text-purple-400",
};

function MetricCard({ label, value, unit, alert }: { label: string; value: string | number; unit: string; alert?: boolean }) {
  return (
    <div className={clsx("bg-gray-900 border rounded-lg p-5", alert ? "border-red-600" : "border-gray-800")}>
      <p className="text-xs text-gray-500 uppercase tracking-wider">{label}</p>
      <p className={clsx("text-3xl font-bold mt-2", alert ? "text-red-400" : "text-white")}>
        {value}
        <span className="text-sm text-gray-500 ml-1">{unit}</span>
      </p>
    </div>
  );
}

export default function GridDashboard() {
  const [status, setStatus] = useState<GridStatus | null>(null);

  useEffect(() => {
    fetchGridStatus().then(setStatus).catch(console.error);
    const timer = setInterval(() => {
      fetchGridStatus().then(setStatus).catch(console.error);
    }, 10000);
    return () => clearInterval(timer);
  }, []);

  if (!status) {
    return <div className="text-gray-500">Loading grid status...</div>;
  }

  const freqAlert = Math.abs(status.frequency_hz - 60.0) > 0.05;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Grid Dashboard</h2>
        <span className={clsx("text-sm font-semibold uppercase px-3 py-1 rounded-full", STATUS_COLORS[status.status] || "text-gray-400", "bg-gray-800")}>
          {status.status}
        </span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        <MetricCard label="Frequency" value={status.frequency_hz.toFixed(3)} unit="Hz" alert={freqAlert} />
        <MetricCard label="Total Load" value={status.total_load_mw.toLocaleString()} unit="MW" />
        <MetricCard label="Total Generation" value={status.total_generation_mw.toLocaleString()} unit="MW" />
        <MetricCard label="Renewable" value={status.renewable_pct.toFixed(1)} unit="%" />
        <MetricCard label="Reserve Margin" value={status.reserve_margin_pct.toFixed(1)} unit="%" alert={status.reserve_margin_pct < 15} />
        <MetricCard label="Active Alerts" value={status.active_alerts} unit="" alert={status.active_alerts > 0} />
        <MetricCard label="Net Load" value={(status.total_load_mw - status.total_generation_mw * status.renewable_pct / 100).toFixed(0)} unit="MW" />
        <MetricCard label="Headroom" value={(status.total_generation_mw - status.total_load_mw).toLocaleString()} unit="MW" />
      </div>

      <div className="mt-8 bg-gray-900 border border-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">System Overview</h3>
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-gray-400">Generation Utilization</span>
            <div className="flex-1 mx-4 bg-gray-800 rounded-full h-3">
              <div
                className="bg-green-500 rounded-full h-3 transition-all"
                style={{ width: `${(status.total_load_mw / status.total_generation_mw * 100).toFixed(0)}%` }}
              />
            </div>
            <span className="text-sm text-gray-300">{(status.total_load_mw / status.total_generation_mw * 100).toFixed(1)}%</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-gray-400">Renewable Penetration</span>
            <div className="flex-1 mx-4 bg-gray-800 rounded-full h-3">
              <div className="bg-yellow-500 rounded-full h-3 transition-all" style={{ width: `${status.renewable_pct}%` }} />
            </div>
            <span className="text-sm text-gray-300">{status.renewable_pct}%</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-gray-400">Reserve Margin</span>
            <div className="flex-1 mx-4 bg-gray-800 rounded-full h-3">
              <div
                className={clsx("rounded-full h-3 transition-all", status.reserve_margin_pct >= 15 ? "bg-green-500" : "bg-red-500")}
                style={{ width: `${Math.min(status.reserve_margin_pct * 2, 100)}%` }}
              />
            </div>
            <span className="text-sm text-gray-300">{status.reserve_margin_pct}%</span>
          </div>
        </div>
      </div>
    </div>
  );
}
