import { useEffect, useState } from "react";
import { fetchConflicts, clearConflict } from "../api";
import type { ConflictDeclaration } from "../types";
import clsx from "clsx";

const SEVERITY_STYLES: Record<string, string> = {
  high: "bg-red-100 text-red-700",
  medium: "bg-yellow-100 text-yellow-700",
  low: "bg-blue-100 text-blue-700",
};

export default function ConflictManager() {
  const [conflicts, setConflicts] = useState<ConflictDeclaration[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | "pending" | "cleared">("all");

  const load = () => {
    setLoading(true);
    fetchConflicts()
      .then((res) => setConflicts(res.data))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleClear = async (id: string) => {
    await clearConflict(id);
    load();
  };

  const filtered = conflicts.filter((c) => {
    if (filter === "pending") return !c.is_cleared;
    if (filter === "cleared") return c.is_cleared;
    return true;
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Conflict of Interest Declarations</h1>
        <div className="flex gap-1">
          {(["all", "pending", "cleared"] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={clsx(
                "px-3 py-1.5 rounded-md text-sm font-medium",
                filter === f ? "bg-brand-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              )}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-center py-12 text-gray-500">Loading...</div>
      ) : filtered.length === 0 ? (
        <div className="text-center py-12 text-gray-500">No conflict declarations found.</div>
      ) : (
        <div className="space-y-3">
          {filtered.map((c) => (
            <div
              key={c.id}
              className={clsx("bg-white border rounded-lg p-4", {
                "opacity-60": c.is_cleared,
              })}
            >
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2 mb-2">
                  <span className={clsx("px-2 py-0.5 rounded text-xs font-bold", SEVERITY_STYLES[c.severity])}>
                    {c.severity.toUpperCase()}
                  </span>
                  <span className="text-sm text-gray-500">{c.conflict_type}</span>
                  {c.is_cleared && (
                    <span className="px-2 py-0.5 rounded bg-green-100 text-green-700 text-xs font-bold">
                      CLEARED
                    </span>
                  )}
                </div>
                {!c.is_cleared && (
                  <button
                    onClick={() => handleClear(c.id)}
                    className="text-sm text-brand-600 hover:text-brand-800 font-medium"
                  >
                    Clear
                  </button>
                )}
              </div>
              <p className="text-sm text-gray-700">{c.description}</p>
              <div className="flex gap-4 mt-2 text-xs text-gray-400">
                <span>Reviewer: {c.reviewer_id.slice(0, 8)}</span>
                <span>Application: {c.application_id.slice(0, 8)}</span>
                <span>Mitigation: {c.mitigation}</span>
                <span>{new Date(c.declared_at).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
