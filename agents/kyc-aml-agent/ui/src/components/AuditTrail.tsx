import React, { useState } from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import type { AuditEntry } from "../types";

export default function AuditTrail() {
  const { data, loading } = usePolling(() => api.recentAudit(100), 10_000);
  const entries = ((data as Record<string, unknown>)?.entries || []) as AuditEntry[];

  const [verifyEntity, setVerifyEntity] = useState({ type: "", id: "" });
  const [verifyResult, setVerifyResult] = useState<Record<string, unknown> | null>(null);

  const handleVerify = async () => {
    if (!verifyEntity.type || !verifyEntity.id) return;
    try {
      const result = await api.verifyAuditChain(verifyEntity.type, verifyEntity.id);
      setVerifyResult(result);
    } catch {
      setVerifyResult({ valid: false, message: "Verification failed — could not reach API" });
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Audit Trail</h2>

      {/* Verification Tool */}
      <div className="bg-gray-800 rounded-lg p-6 mb-6">
        <h3 className="text-lg font-semibold mb-3">Hash Chain Verification</h3>
        <p className="text-sm text-gray-400 mb-4">
          Verify the integrity of the audit chain for any entity. Each audit entry is cryptographically
          linked to the previous entry. Any tampering will break the chain.
        </p>
        <div className="flex gap-3 items-end">
          <div>
            <label className="text-xs text-gray-400">Entity Type</label>
            <select
              value={verifyEntity.type}
              onChange={(e) => setVerifyEntity((p) => ({ ...p, type: e.target.value }))}
              className="block w-40 bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm mt-1"
            >
              <option value="">Select...</option>
              <option value="screening">Screening</option>
              <option value="alert">Alert</option>
              <option value="case">Case</option>
              <option value="sar">SAR</option>
            </select>
          </div>
          <div className="flex-1">
            <label className="text-xs text-gray-400">Entity ID</label>
            <input
              value={verifyEntity.id}
              onChange={(e) => setVerifyEntity((p) => ({ ...p, id: e.target.value }))}
              className="block w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm mt-1 font-mono"
              placeholder="UUID"
            />
          </div>
          <button
            onClick={handleVerify}
            className="px-4 py-2 bg-compliance-600 hover:bg-compliance-700 rounded text-sm"
          >
            Verify Chain
          </button>
        </div>

        {verifyResult && (
          <div className={`mt-4 p-3 rounded text-sm ${
            (verifyResult as Record<string, unknown>).valid ? "bg-green-900/30 border border-green-700" : "bg-red-900/30 border border-red-700"
          }`}>
            <div className="font-semibold">
              {(verifyResult as Record<string, unknown>).valid ? "CHAIN INTEGRITY VERIFIED" : "INTEGRITY VIOLATION DETECTED"}
            </div>
            <div className="text-xs mt-1 text-gray-300">{String((verifyResult as Record<string, unknown>).message)}</div>
            {(verifyResult as Record<string, unknown>).entry_count !== undefined && (
              <div className="text-xs mt-1 text-gray-400">Entries checked: {String((verifyResult as Record<string, unknown>).entry_count)}</div>
            )}
          </div>
        )}
      </div>

      {/* Audit Log */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Recent Audit Activity</h3>

        {loading ? (
          <div className="text-gray-400">Loading audit trail...</div>
        ) : entries.length === 0 ? (
          <div className="text-gray-400 text-sm">No audit entries yet. Submit a screening to create entries.</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Timestamp</th>
                <th className="text-left py-2">Entity</th>
                <th className="text-left py-2">Action</th>
                <th className="text-left py-2">Actor</th>
                <th className="text-left py-2">Hash</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                  <td className="py-2 text-gray-400 text-xs font-mono">
                    {new Date(entry.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2">
                    <span className="text-xs bg-gray-700 px-2 py-0.5 rounded">{entry.entity_type}</span>
                    <span className="text-xs text-gray-500 ml-1 font-mono">{entry.entity_id.slice(0, 8)}...</span>
                  </td>
                  <td className="py-2">
                    <span className={`text-xs font-medium ${
                      entry.action === "created" ? "text-green-400" :
                      entry.action === "status_changed" ? "text-yellow-400" :
                      entry.action === "completed" ? "text-blue-400" :
                      "text-gray-300"
                    }`}>
                      {entry.action}
                    </span>
                  </td>
                  <td className="py-2 text-gray-300">{entry.actor}</td>
                  <td className="py-2 text-xs font-mono text-gray-500">
                    {entry.entry_hash ? entry.entry_hash.slice(0, 12) + "..." : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
