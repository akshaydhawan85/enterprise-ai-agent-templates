import React from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { SAR } from "../types";

export default function SARGenerator() {
  const { data, loading } = usePolling(() => api.listSARs(), 10_000);
  const sars = ((data as Record<string, unknown>)?.items || []) as SAR[];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Suspicious Activity Reports</h2>

      {loading ? (
        <div className="text-gray-400">Loading SARs...</div>
      ) : sars.length === 0 ? (
        <div className="bg-gray-800 rounded-lg p-8 text-center text-gray-400">
          No SARs generated yet. SARs are created when investigation cases warrant filing.
        </div>
      ) : (
        <div className="space-y-4">
          {sars.map((sar) => (
            <div key={sar.id} className="bg-gray-800 rounded-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold">{sar.customer_name}</h3>
                  <div className="flex items-center gap-3 mt-1">
                    <StatusBadge type="sar" value={sar.status} />
                    <span className="text-sm text-gray-400">Filing: {sar.filing_type}</span>
                    {sar.fincen_confirmation && (
                      <span className="text-xs text-green-400 font-mono">{sar.fincen_confirmation}</span>
                    )}
                  </div>
                </div>
                {sar.amount_involved && (
                  <div className="text-right">
                    <div className="text-2xl font-bold">${sar.amount_involved.toLocaleString()}</div>
                    <div className="text-xs text-gray-400">Amount Involved</div>
                  </div>
                )}
              </div>

              {/* Activity Types */}
              {sar.suspicious_activity_types.length > 0 && (
                <div className="flex gap-2 flex-wrap mb-4">
                  {sar.suspicious_activity_types.map((t) => (
                    <span key={t} className="text-xs bg-red-900/50 text-red-300 px-2 py-1 rounded">
                      {t.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              )}

              {/* Narrative Preview */}
              {sar.narrative && (
                <div className="bg-gray-900 rounded p-4 font-mono text-xs text-gray-300 whitespace-pre-wrap max-h-96 overflow-y-auto">
                  {sar.narrative.full_narrative}
                </div>
              )}

              <div className="mt-4 flex gap-4 text-xs text-gray-500">
                <span>SAR ID: {sar.id.slice(0, 8)}...</span>
                <span>Case: {sar.case_id.slice(0, 8)}...</span>
                <span>Prepared: {sar.prepared_by}</span>
                {sar.filed_at && <span>Filed: {new Date(sar.filed_at).toLocaleString()}</span>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
