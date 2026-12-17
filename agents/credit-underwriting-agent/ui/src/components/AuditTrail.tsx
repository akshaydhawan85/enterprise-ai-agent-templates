import React, { useEffect, useState } from "react";
import { api } from "../api/client";

interface AuditEntryRow {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor: string;
  timestamp: string;
}

export default function AuditTrail() {
  const [entries, setEntries] = useState<AuditEntryRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadAudit();
  }, []);

  const loadAudit = async () => {
    try {
      const result = await api.recentAudit(100);
      setEntries((result.entries || []) as AuditEntryRow[]);
    } catch {
      // handle
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <p className="text-gray-500">Loading audit trail...</p>;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Audit Trail</h2>

      {entries.length === 0 ? (
        <p className="text-gray-500 text-sm">No audit entries yet. Activity will appear here as you use the system.</p>
      ) : (
        <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-700">
                <th className="text-left py-3 px-4 text-gray-400">Timestamp</th>
                <th className="text-left py-3 px-4 text-gray-400">Entity</th>
                <th className="text-left py-3 px-4 text-gray-400">Action</th>
                <th className="text-left py-3 px-4 text-gray-400">Actor</th>
                <th className="text-left py-3 px-4 text-gray-400">Entity ID</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => (
                <tr key={e.id} className="border-b border-gray-800 hover:bg-gray-750">
                  <td className="py-2 px-4 text-gray-400 text-xs font-mono">{new Date(e.timestamp).toLocaleString()}</td>
                  <td className="py-2 px-4 text-gray-300">{e.entity_type}</td>
                  <td className="py-2 px-4">
                    <span className="px-2 py-0.5 bg-gray-700 rounded text-xs text-gray-300">
                      {e.action.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="py-2 px-4 text-gray-400">{e.actor}</td>
                  <td className="py-2 px-4 text-gray-500 font-mono text-xs truncate max-w-[200px]">{e.entity_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
