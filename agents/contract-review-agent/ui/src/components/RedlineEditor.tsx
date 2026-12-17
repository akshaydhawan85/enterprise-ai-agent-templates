import React, { useEffect, useState } from "react";
import { getRedlines, acceptRedline } from "../api";
import type { Redline } from "../types";

interface Props {
  contractId: string;
}

export function RedlineEditor({ contractId }: Props) {
  const [redlines, setRedlines] = useState<Redline[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("all");

  useEffect(() => {
    setLoading(true);
    getRedlines(contractId)
      .then((data) => setRedlines(data as Redline[]))
      .finally(() => setLoading(false));
  }, [contractId]);

  const handleAccept = async (id: string, accepted: boolean) => {
    await acceptRedline(id, accepted);
    setRedlines((prev) =>
      prev.map((r) => (r.id === id ? { ...r, is_accepted: accepted } : r))
    );
  };

  if (loading) return <p className="text-gray-500">Loading redlines...</p>;

  const filtered = filter === "all" ? redlines : redlines.filter((r) => r.option_level === filter);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Redline Suggestions ({redlines.length})</h2>
        <div className="flex gap-2">
          {["all", "preferred", "acceptable", "minimum"].map((level) => (
            <button
              key={level}
              onClick={() => setFilter(level)}
              className={`px-3 py-1 rounded text-sm capitalize ${
                filter === level ? "bg-blue-600 text-white" : "bg-gray-100"
              }`}
            >
              {level}
            </button>
          ))}
        </div>
      </div>

      {filtered.map((redline) => (
        <div key={redline.id} className="bg-white rounded-lg border p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className={`px-2 py-0.5 rounded text-xs font-medium capitalize ${
              redline.option_level === "preferred" ? "bg-green-100 text-green-800" :
              redline.option_level === "acceptable" ? "bg-amber-100 text-amber-800" :
              "bg-red-100 text-red-800"
            }`}>
              {redline.option_level}
            </span>
            <div className="flex items-center gap-2">
              {redline.is_accepted === null ? (
                <>
                  <button
                    onClick={() => handleAccept(redline.id, true)}
                    className="px-3 py-1 bg-green-100 text-green-700 rounded text-xs font-medium hover:bg-green-200"
                  >
                    Accept
                  </button>
                  <button
                    onClick={() => handleAccept(redline.id, false)}
                    className="px-3 py-1 bg-red-100 text-red-700 rounded text-xs font-medium hover:bg-red-200"
                  >
                    Reject
                  </button>
                </>
              ) : (
                <span className={`px-2 py-0.5 rounded text-xs ${
                  redline.is_accepted ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"
                }`}>
                  {redline.is_accepted ? "Accepted" : "Rejected"}
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <h4 className="text-xs font-semibold text-gray-500 mb-1 uppercase">Original</h4>
              <div className="text-sm bg-red-50 p-3 rounded border border-red-200 whitespace-pre-wrap">
                {redline.original_text.slice(0, 500)}
              </div>
            </div>
            <div>
              <h4 className="text-xs font-semibold text-gray-500 mb-1 uppercase">Suggested</h4>
              <div className="text-sm bg-green-50 p-3 rounded border border-green-200 whitespace-pre-wrap">
                {redline.suggested_text.slice(0, 500)}
              </div>
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold text-gray-500 mb-1">Rationale</h4>
            <p className="text-sm text-gray-700">{redline.rationale}</p>
          </div>

          {redline.talking_points && redline.talking_points.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 mb-1">Talking Points</h4>
              <ul className="list-disc list-inside text-sm text-gray-600 space-y-0.5">
                {redline.talking_points.map((tp, i) => (
                  <li key={i}>{tp}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ))}

      {filtered.length === 0 && (
        <p className="text-gray-400 text-center py-8">No redline suggestions for this filter</p>
      )}
    </div>
  );
}
