import React, { useState } from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { Case } from "../types";

export default function CaseManager() {
  const [filter, setFilter] = useState("all");
  const { data, loading, refresh } = usePolling(
    () => api.listCases(filter !== "all" ? { status: filter } : undefined),
    10_000
  );

  const [selectedCase, setSelectedCase] = useState<Case | null>(null);
  const [escalateForm, setEscalateForm] = useState({ to: "", reason: "" });
  const [showEscalate, setShowEscalate] = useState(false);

  const cases = ((data as Record<string, unknown>)?.items || []) as Case[];

  const handleEscalate = async (caseId: string) => {
    try {
      await api.escalateCase(caseId, {
        escalated_to: escalateForm.to,
        reason: escalateForm.reason,
        analyst_id: "analyst-1",
      });
      setShowEscalate(false);
      setEscalateForm({ to: "", reason: "" });
      refresh();
    } catch {
      // Error
    }
  };

  const handleResolve = async (caseId: string, fileSar: boolean) => {
    try {
      await api.resolveCase(caseId, {
        resolution: "Investigation complete",
        analyst_id: "analyst-1",
        file_sar: fileSar,
      });
      refresh();
    } catch {
      // Error
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Investigation Cases</h2>
        <div className="flex gap-2">
          {["all", "new", "investigating", "escalated", "resolved", "sar_filed"].map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`px-3 py-1 rounded text-sm ${
                filter === s ? "bg-compliance-600 text-white" : "bg-gray-700 text-gray-300 hover:bg-gray-600"
              }`}
            >
              {s.replace(/_/g, " ").charAt(0).toUpperCase() + s.replace(/_/g, " ").slice(1)}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-gray-400">Loading cases...</div>
      ) : cases.length === 0 ? (
        <div className="bg-gray-800 rounded-lg p-8 text-center text-gray-400">
          No cases found. Cases are created when high-risk screenings require investigation.
        </div>
      ) : (
        <div className="space-y-3">
          {cases.map((c) => (
            <div key={c.id} className="bg-gray-800 rounded-lg p-4">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3">
                    <h3 className="font-semibold">{c.customer_name}</h3>
                    <StatusBadge type="risk" value={c.risk_level} />
                    <StatusBadge type="case" value={c.status} />
                  </div>
                  <p className="text-sm text-gray-300 mt-2">{c.summary}</p>
                  <div className="text-xs text-gray-500 mt-2">
                    Evidence: {c.evidence.length} items | Notes: {c.notes.length} | Created: {new Date(c.created_at).toLocaleString()}
                  </div>
                  {c.escalation_reason && (
                    <div className="text-xs text-yellow-400 mt-1">
                      Escalation: {c.escalation_reason} (to: {c.escalated_to})
                    </div>
                  )}
                  {c.resolution && (
                    <div className="text-xs text-green-400 mt-1">Resolution: {c.resolution}</div>
                  )}
                  {c.sar_id && (
                    <div className="text-xs text-purple-400 mt-1">SAR: {c.sar_id}</div>
                  )}
                </div>

                <div className="flex flex-col gap-2 ml-4">
                  {c.status === "investigating" && (
                    <>
                      <button
                        onClick={() => { setSelectedCase(c); setShowEscalate(true); }}
                        className="px-3 py-1 bg-red-600 hover:bg-red-700 rounded text-sm"
                      >
                        Escalate
                      </button>
                      <button
                        onClick={() => handleResolve(c.id, false)}
                        className="px-3 py-1 bg-green-600 hover:bg-green-700 rounded text-sm"
                      >
                        Resolve
                      </button>
                      <button
                        onClick={() => handleResolve(c.id, true)}
                        className="px-3 py-1 bg-purple-600 hover:bg-purple-700 rounded text-sm"
                      >
                        File SAR
                      </button>
                    </>
                  )}
                  {c.status === "new" && (
                    <button
                      onClick={async () => {
                        try {
                          await api.escalateCase(c.id, {
                            escalated_to: "analyst-1",
                            reason: "Starting investigation",
                            analyst_id: "analyst-1",
                          });
                          refresh();
                        } catch { /* handled */ }
                      }}
                      className="px-3 py-1 bg-blue-600 hover:bg-blue-700 rounded text-sm"
                    >
                      Investigate
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Escalation Modal */}
      {showEscalate && selectedCase && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-gray-800 rounded-lg p-6 w-96">
            <h3 className="text-lg font-bold mb-4">Escalate Case</h3>
            <div className="space-y-3">
              <div>
                <label className="text-sm text-gray-400">Escalate To</label>
                <input
                  value={escalateForm.to}
                  onChange={(e) => setEscalateForm((p) => ({ ...p, to: e.target.value }))}
                  className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm mt-1"
                  placeholder="Senior analyst or BSA officer"
                />
              </div>
              <div>
                <label className="text-sm text-gray-400">Reason</label>
                <textarea
                  value={escalateForm.reason}
                  onChange={(e) => setEscalateForm((p) => ({ ...p, reason: e.target.value }))}
                  className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm mt-1 h-20"
                  placeholder="Reason for escalation"
                />
              </div>
              <div className="flex gap-2 justify-end">
                <button onClick={() => setShowEscalate(false)} className="px-4 py-2 bg-gray-600 rounded text-sm">Cancel</button>
                <button onClick={() => handleEscalate(selectedCase.id)} className="px-4 py-2 bg-red-600 rounded text-sm">Escalate</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
