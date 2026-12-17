import React, { useState } from "react";
import { api } from "../api/client";
import type { CovenantItem } from "../types";

export default function CovenantEditor() {
  const [applicationId, setApplicationId] = useState("");
  const [covenants, setCovenants] = useState<CovenantItem[]>([]);
  const [riskRating, setRiskRating] = useState("");
  const [notes, setNotes] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleLoad = async () => {
    if (!applicationId) return;
    setLoading(true);
    setError(null);

    try {
      const result = await api.getCovenants(applicationId);
      setCovenants((result.covenants || []) as CovenantItem[]);
      setRiskRating((result.risk_rating as string) || "");
      setNotes((result.notes || []) as string[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load covenants");
    } finally {
      setLoading(false);
    }
  };

  const typeColors: Record<string, string> = {
    financial: "bg-blue-900/30 border-blue-700",
    reporting: "bg-purple-900/30 border-purple-700",
    affirmative: "bg-emerald-900/30 border-emerald-700",
    negative: "bg-red-900/30 border-red-700",
  };

  const typeLabels: Record<string, string> = {
    financial: "Financial",
    reporting: "Reporting",
    affirmative: "Affirmative",
    negative: "Negative",
  };

  const grouped = covenants.reduce<Record<string, CovenantItem[]>>((acc, c) => {
    const key = c.type || "other";
    if (!acc[key]) acc[key] = [];
    acc[key].push(c);
    return acc;
  }, {});

  const inputClass = "bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-credit-500";

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Covenant Package</h2>

      <div className="flex gap-3 mb-6">
        <input
          value={applicationId}
          onChange={(e) => setApplicationId(e.target.value)}
          placeholder="Application ID"
          className={`flex-1 ${inputClass}`}
        />
        <button onClick={handleLoad} disabled={loading} className="bg-credit-600 hover:bg-credit-700 text-white px-5 py-2 rounded-lg text-sm">
          {loading ? "Loading..." : "Load Covenants"}
        </button>
      </div>

      {error && <p className="text-red-400 text-sm mb-4">{error}</p>}

      {riskRating && (
        <p className="text-sm text-gray-400 mb-4">
          Risk Rating: <span className="text-credit-400 font-semibold">{riskRating.toUpperCase()}</span>
          {" | "}
          {covenants.length} covenants generated
        </p>
      )}

      {Object.entries(grouped).map(([type, items]) => (
        <div key={type} className="mb-6">
          <h3 className="text-lg font-semibold mb-3">
            {typeLabels[type] || type} Covenants ({items.length})
          </h3>
          <div className="space-y-3">
            {items.map((c) => (
              <div key={c.id} className={`rounded-lg p-4 border ${typeColors[type] || "bg-gray-800 border-gray-700"}`}>
                <div className="flex items-start justify-between">
                  <div>
                    <p className="font-medium text-gray-200">{c.name}</p>
                    <p className="text-sm text-gray-400 mt-1">{c.description}</p>
                  </div>
                  <div className="text-right text-xs text-gray-500 shrink-0 ml-4">
                    {c.threshold_value !== null && c.threshold_value !== undefined && (
                      <p>Threshold: {c.threshold_operator} {c.threshold_value}</p>
                    )}
                    <p>Frequency: {c.frequency}</p>
                    <p>Cure: {c.cure_period_days}d</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      {notes.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mt-4">
          <h4 className="text-sm font-semibold text-gray-300 mb-2">Notes</h4>
          <ul className="list-disc pl-5 text-sm text-gray-400">
            {notes.map((n, i) => <li key={i}>{n}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
