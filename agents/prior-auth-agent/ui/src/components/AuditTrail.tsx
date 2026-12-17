import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import type { AuditEntry } from "../types";

export default function AuditTrail() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [limit, setLimit] = useState(50);

  // Entity-specific lookup
  const [entityType, setEntityType] = useState("auth_request");
  const [entityId, setEntityId] = useState("");
  const [entityEntries, setEntityEntries] = useState<AuditEntry[] | null>(null);
  const [verificationResult, setVerificationResult] = useState<Record<string, unknown> | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);

  useEffect(() => {
    api
      .recentAudit(limit)
      .then((res) => {
        const data = res as Record<string, unknown>;
        setEntries((data.entries || []) as AuditEntry[]);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)))
      .finally(() => setLoading(false));
  }, [limit]);

  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!entityId.trim()) return;
    setLookupLoading(true);
    setEntityEntries(null);
    setVerificationResult(null);

    try {
      const [trailRes, verifyRes] = await Promise.all([
        api.getAuditTrail(entityType, entityId.trim()),
        api.verifyAuditChain(entityType, entityId.trim()),
      ]);
      const trailData = trailRes as Record<string, unknown>;
      setEntityEntries((trailData.entries || []) as AuditEntry[]);
      setVerificationResult(verifyRes as Record<string, unknown>);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLookupLoading(false);
    }
  };

  if (loading) return <div className="text-gray-400">Loading audit trail...</div>;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Audit Trail</h2>

      {/* Entity Lookup */}
      <div className="bg-gray-800 rounded-lg p-6 mb-6">
        <h3 className="text-lg font-semibold mb-4">Lookup Entity Audit Trail</h3>
        <form onSubmit={handleLookup} className="flex gap-4 items-end">
          <div>
            <label className="block text-sm text-gray-400 mb-1">Entity Type</label>
            <select
              value={entityType}
              onChange={(e) => setEntityType(e.target.value)}
              className="bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
            >
              <option value="auth_request">Auth Request</option>
              <option value="appeal">Appeal</option>
              <option value="review">Review</option>
              <option value="patient">Patient</option>
            </select>
          </div>
          <div className="flex-1">
            <label className="block text-sm text-gray-400 mb-1">Entity ID</label>
            <input
              type="text"
              value={entityId}
              onChange={(e) => setEntityId(e.target.value)}
              className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white font-mono focus:border-clinical-500 focus:outline-none"
              placeholder="Enter entity ID..."
            />
          </div>
          <button
            type="submit"
            disabled={lookupLoading}
            className="px-4 py-2 bg-clinical-600 text-white rounded hover:bg-clinical-700 disabled:bg-gray-600"
          >
            {lookupLoading ? "Looking up..." : "Lookup"}
          </button>
        </form>

        {/* Verification Result */}
        {verificationResult && (
          <div className="mt-4 flex items-center gap-3">
            <span className="text-sm text-gray-400">Chain Verification:</span>
            {verificationResult.valid ? (
              <span className="text-sm text-green-400 font-bold">VALID</span>
            ) : (
              <span className="text-sm text-red-400 font-bold">INVALID</span>
            )}
            {verificationResult.total_entries != null && (
              <span className="text-xs text-gray-500">
                ({String(verificationResult.total_entries)} entries checked)
              </span>
            )}
          </div>
        )}

        {/* Entity Entries */}
        {entityEntries !== null && (
          <div className="mt-4">
            {entityEntries.length === 0 ? (
              <p className="text-gray-400 text-sm">No audit entries found for this entity.</p>
            ) : (
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {entityEntries.map((entry) => (
                  <AuditEntryRow key={entry.id} entry={entry} />
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Recent Activity */}
      <div className="bg-gray-800 rounded-lg p-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold">Recent Activity</h3>
          <div className="flex items-center gap-2">
            <label className="text-sm text-gray-400">Show:</label>
            <select
              value={String(limit)}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-white text-sm"
            >
              <option value="20">20</option>
              <option value="50">50</option>
              <option value="100">100</option>
              <option value="200">200</option>
            </select>
          </div>
        </div>

        {error ? (
          <p className="text-gray-400 text-sm">
            Connect the backend API to see audit trail data.
          </p>
        ) : entries.length === 0 ? (
          <p className="text-gray-400 text-sm">No audit entries yet.</p>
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
                  <td className="py-2 text-gray-400 text-xs">
                    {new Date(entry.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2">
                    <span className="text-xs bg-gray-700 rounded px-1.5 py-0.5">
                      {entry.entity_type}
                    </span>
                    <span className="text-xs text-gray-500 font-mono ml-1">
                      {entry.entity_id.substring(0, 8)}
                    </span>
                  </td>
                  <td className="py-2">
                    <span
                      className={`text-xs font-bold px-1.5 py-0.5 rounded ${
                        entry.action === "created"
                          ? "bg-green-900/50 text-green-400"
                          : entry.action === "submitted"
                          ? "bg-blue-900/50 text-blue-400"
                          : entry.action === "approved"
                          ? "bg-green-900/50 text-green-400"
                          : entry.action === "denied"
                          ? "bg-red-900/50 text-red-400"
                          : entry.action === "appealed"
                          ? "bg-purple-900/50 text-purple-400"
                          : "bg-gray-700 text-gray-300"
                      }`}
                    >
                      {entry.action}
                    </span>
                  </td>
                  <td className="py-2 text-gray-300">{entry.actor}</td>
                  <td className="py-2 text-xs text-gray-600 font-mono">
                    {entry.entry_hash ? entry.entry_hash.substring(0, 12) + "..." : "--"}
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

function AuditEntryRow({ entry }: { entry: AuditEntry }) {
  return (
    <div className="flex items-center gap-4 text-sm py-2 px-3 bg-gray-900 rounded">
      <span className="text-gray-500 text-xs w-36">
        {new Date(entry.timestamp).toLocaleString()}
      </span>
      <span
        className={`text-xs font-bold px-1.5 py-0.5 rounded ${
          entry.action === "created"
            ? "bg-green-900/50 text-green-400"
            : entry.action === "submitted"
            ? "bg-blue-900/50 text-blue-400"
            : entry.action === "approved"
            ? "bg-green-900/50 text-green-400"
            : entry.action === "denied"
            ? "bg-red-900/50 text-red-400"
            : "bg-gray-700 text-gray-300"
        }`}
      >
        {entry.action}
      </span>
      <span className="text-gray-400 text-xs">{entry.actor}</span>
      {entry.entry_hash && (
        <span className="text-xs text-gray-600 font-mono ml-auto">
          {entry.entry_hash.substring(0, 12)}...
        </span>
      )}
    </div>
  );
}
