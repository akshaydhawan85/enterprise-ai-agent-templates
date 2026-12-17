import React, { useState } from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { Alert } from "../types";

export default function AlertQueue() {
  const [filter, setFilter] = useState<string>("all");
  const { data, loading, refresh } = usePolling(
    () => api.listAlerts(filter !== "all" ? { risk_level: filter } : undefined),
    10_000
  );

  const [acknowledging, setAcknowledging] = useState<string | null>(null);

  const handleAcknowledge = async (alertId: string) => {
    setAcknowledging(alertId);
    try {
      await api.acknowledgeAlert(alertId, "analyst-1", "Reviewed and acknowledged");
      refresh();
    } catch {
      // Error handling
    } finally {
      setAcknowledging(null);
    }
  };

  const alerts = ((data as Record<string, unknown>)?.items || []) as Alert[];

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Alert Queue</h2>
        <div className="flex gap-2">
          {["all", "critical", "high", "medium", "low"].map((level) => (
            <button
              key={level}
              onClick={() => setFilter(level)}
              className={`px-3 py-1 rounded text-sm ${
                filter === level ? "bg-compliance-600 text-white" : "bg-gray-700 text-gray-300 hover:bg-gray-600"
              }`}
            >
              {level.charAt(0).toUpperCase() + level.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-gray-400">Loading alerts...</div>
      ) : alerts.length === 0 ? (
        <div className="bg-gray-800 rounded-lg p-8 text-center text-gray-400">
          No alerts found. Submit a customer screening to generate alerts.
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((alert) => (
            <div
              key={alert.id}
              className={`bg-gray-800 rounded-lg p-4 border-l-4 ${
                alert.risk_level === "critical"
                  ? "border-red-600"
                  : alert.risk_level === "high"
                  ? "border-red-500"
                  : alert.risk_level === "medium"
                  ? "border-yellow-500"
                  : "border-green-500"
              }`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3">
                    <h3 className="font-semibold">{alert.customer_name}</h3>
                    <StatusBadge type="risk" value={alert.risk_level} />
                    <StatusBadge type="alert" value={alert.status} />
                    <span className="text-sm font-mono text-gray-400">Score: {alert.risk_score}</span>
                  </div>
                  <p className="text-sm text-gray-300 mt-2">{alert.summary}</p>
                  <div className="text-xs text-gray-500 mt-2">
                    Type: {alert.alert_type.replace(/_/g, " ")} | Created: {new Date(alert.created_at).toLocaleString()}
                  </div>
                </div>

                <div className="flex gap-2 ml-4">
                  {alert.status === "new" && (
                    <button
                      onClick={() => handleAcknowledge(alert.id)}
                      disabled={acknowledging === alert.id}
                      className="px-3 py-1 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded text-sm"
                    >
                      {acknowledging === alert.id ? "..." : "Acknowledge"}
                    </button>
                  )}
                  <button className="px-3 py-1 bg-orange-600 hover:bg-orange-700 rounded text-sm">
                    Investigate
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
