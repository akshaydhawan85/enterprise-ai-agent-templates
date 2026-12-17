import { useEffect, useState } from "react";
import type { Anomaly, AnomalySeverity } from "../types";
import { getAnomalies, acknowledgeAnomaly } from "../api";

interface Props {
  assetId: string | null;
}

const SEVERITY_STYLES: Record<AnomalySeverity, string> = {
  info: "bg-blue-100 text-blue-800 border-blue-300",
  warning: "bg-yellow-100 text-yellow-800 border-yellow-300",
  critical: "bg-orange-100 text-orange-800 border-orange-300",
  emergency: "bg-red-100 text-red-800 border-red-300",
};

export default function AnomalyAlerts({ assetId }: Props) {
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState<AnomalySeverity | "">("");

  useEffect(() => {
    if (!assetId) return;
    setLoading(true);
    getAnomalies(assetId)
      .then(setAnomalies)
      .finally(() => setLoading(false));
  }, [assetId]);

  const handleAcknowledge = async (id: string) => {
    await acknowledgeAnomaly(id, "current-user");
    setAnomalies((prev) => prev.map((a) => (a.id === id ? { ...a, is_acknowledged: true } : a)));
  };

  if (!assetId) {
    return (
      <div className="text-center py-20 text-gray-400">
        Select an asset to view anomaly alerts
      </div>
    );
  }

  const filtered = filter ? anomalies.filter((a) => a.severity === filter) : anomalies;
  const severityCounts = anomalies.reduce<Record<string, number>>((acc, a) => {
    acc[a.severity] = (acc[a.severity] || 0) + 1;
    return acc;
  }, {});

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Anomaly Alerts</h2>

      {/* Severity filter */}
      <div className="flex gap-2 mb-6">
        {(["emergency", "critical", "warning", "info"] as AnomalySeverity[]).map((s) => (
          <button
            key={s}
            onClick={() => setFilter(filter === s ? "" : s)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              filter === s ? "ring-2 ring-brand-500" : ""
            } ${SEVERITY_STYLES[s]}`}
          >
            {s.toUpperCase()} ({severityCounts[s] || 0})
          </button>
        ))}
      </div>

      {loading && <p className="text-gray-400">Loading anomalies...</p>}

      <div className="space-y-3">
        {filtered.map((anomaly) => (
          <div
            key={anomaly.id}
            className={`p-4 rounded-lg border-l-4 bg-white shadow-sm ${
              SEVERITY_STYLES[anomaly.severity].split(" ").find((c) => c.startsWith("border-")) ?? ""
            }`}
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded text-xs font-medium ${SEVERITY_STYLES[anomaly.severity]}`}
                  >
                    {anomaly.severity.toUpperCase()}
                  </span>
                  <span className="text-xs text-gray-500">
                    Score: {anomaly.anomaly_score.toFixed(0)}/100
                  </span>
                  <span className="text-xs text-gray-400">
                    {anomaly.detection_method}
                  </span>
                  {anomaly.is_acknowledged && (
                    <span className="text-xs text-green-600 font-medium">Acknowledged</span>
                  )}
                </div>
                <p className="mt-1 text-sm text-gray-800">{anomaly.description}</p>
                <div className="mt-1 text-xs text-gray-500">
                  Sensor: {anomaly.sensor_id.slice(0, 8)}... | Value: {anomaly.sensor_value.toFixed(2)}
                  {anomaly.expected_value != null && ` | Expected: ${anomaly.expected_value.toFixed(2)}`}
                  {" | "}
                  {new Date(anomaly.detected_at).toLocaleString()}
                </div>
              </div>
              {!anomaly.is_acknowledged && (
                <button
                  onClick={() => handleAcknowledge(anomaly.id)}
                  className="ml-4 px-3 py-1 text-xs bg-gray-100 rounded hover:bg-gray-200 transition"
                >
                  Acknowledge
                </button>
              )}
            </div>
          </div>
        ))}
        {filtered.length === 0 && !loading && (
          <p className="text-center py-10 text-gray-400">No anomalies detected</p>
        )}
      </div>
    </div>
  );
}
