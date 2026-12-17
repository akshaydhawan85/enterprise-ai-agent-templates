import React, { useEffect, useState } from "react";
import { getSegments, runSegmentation } from "../api";
import type { Segment, PaginatedResponse } from "../types";

export default function SegmentationView() {
  const [segments, setSegments] = useState<PaginatedResponse<Segment> | null>(null);
  const [selectedType, setSelectedType] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<any>(null);

  useEffect(() => {
    loadSegments();
  }, [selectedType]);

  async function loadSegments() {
    setLoading(true);
    try {
      const data = await getSegments(1, 50, selectedType || undefined);
      setSegments(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleRunSegmentation(type: string) {
    setRunning(true);
    setRunResult(null);
    try {
      const result = await runSegmentation(type);
      setRunResult(result);
      await loadSegments();
    } catch (err: any) {
      setRunResult({ error: err.message });
    } finally {
      setRunning(false);
    }
  }

  const typeColors: Record<string, string> = {
    rfm: "bg-blue-100 text-blue-700",
    value_tier: "bg-purple-100 text-purple-700",
    behavioral: "bg-green-100 text-green-700",
    lifecycle: "bg-orange-100 text-orange-700",
    custom: "bg-gray-100 text-gray-700",
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-gray-800">Customer Segments</h2>
        <div className="flex gap-2">
          {["rfm", "value_tier", "behavioral"].map((type) => (
            <button
              key={type}
              onClick={() => handleRunSegmentation(type)}
              disabled={running}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm disabled:opacity-50 transition"
            >
              {running ? "Running..." : `Run ${type.toUpperCase()}`}
            </button>
          ))}
        </div>
      </div>

      {runResult && (
        <div className={`mb-4 p-4 rounded-lg text-sm ${runResult.error ? "bg-red-50 text-red-700" : "bg-green-50 text-green-700"}`}>
          {runResult.error
            ? `Error: ${runResult.error}`
            : `Created ${runResult.segments_created} segments, assigned ${runResult.customers_assigned} customers.`}
        </div>
      )}

      {/* Filter */}
      <div className="mb-4 flex gap-2">
        <button
          onClick={() => setSelectedType("")}
          className={`px-3 py-1.5 rounded-lg text-sm transition ${!selectedType ? "bg-gray-800 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"}`}
        >
          All
        </button>
        {["rfm", "value_tier", "behavioral", "lifecycle"].map((t) => (
          <button
            key={t}
            onClick={() => setSelectedType(t)}
            className={`px-3 py-1.5 rounded-lg text-sm transition ${selectedType === t ? "bg-gray-800 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"}`}
          >
            {t.replace("_", " ").toUpperCase()}
          </button>
        ))}
      </div>

      {/* Segments Grid */}
      {loading ? (
        <div className="text-center py-8 text-gray-400">Loading segments...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {segments?.items.map((seg) => (
            <div key={seg.id} className="bg-white rounded-xl shadow p-5 hover:shadow-md transition">
              <div className="flex items-start justify-between mb-3">
                <h3 className="font-semibold text-gray-800">{seg.name}</h3>
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${typeColors[seg.segment_type] || "bg-gray-100 text-gray-600"}`}>
                  {seg.segment_type}
                </span>
              </div>
              {seg.description && (
                <p className="text-sm text-gray-500 mb-3">{seg.description}</p>
              )}
              <div className="grid grid-cols-3 gap-2 text-center">
                <div>
                  <p className="text-lg font-bold text-gray-800">{seg.customer_count.toLocaleString()}</p>
                  <p className="text-xs text-gray-400">Customers</p>
                </div>
                <div>
                  <p className="text-lg font-bold text-green-600">
                    {seg.avg_clv != null ? `$${seg.avg_clv.toFixed(0)}` : "--"}
                  </p>
                  <p className="text-xs text-gray-400">Avg CLV</p>
                </div>
                <div>
                  <p className={`text-lg font-bold ${seg.avg_churn_risk != null && seg.avg_churn_risk >= 60 ? "text-red-600" : "text-gray-600"}`}>
                    {seg.avg_churn_risk != null ? `${seg.avg_churn_risk.toFixed(0)}%` : "--"}
                  </p>
                  <p className="text-xs text-gray-400">Churn Risk</p>
                </div>
              </div>
            </div>
          ))}
          {segments?.items.length === 0 && (
            <div className="col-span-3 text-center py-12 text-gray-400">
              No segments found. Run segmentation to create segments.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
