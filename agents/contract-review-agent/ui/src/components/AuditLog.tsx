import React, { useEffect, useState } from "react";
import { getAuditLog, validateAuditChain } from "../api";
import type { AuditEntry } from "../types";

interface Props {
  contractId: string;
}

interface AuditLogData {
  entries: AuditEntry[];
  total: number;
  chain_valid: boolean;
}

export function AuditLog({ contractId }: Props) {
  const [log, setLog] = useState<AuditLogData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getAuditLog(contractId)
      .then((data) => setLog(data as AuditLogData))
      .finally(() => setLoading(false));
  }, [contractId]);

  if (loading) return <p className="text-gray-500">Loading audit log...</p>;
  if (!log) return <p className="text-red-500">Audit data unavailable</p>;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Audit Trail ({log.total} entries)</h2>
        <span className={`px-3 py-1 rounded text-sm font-medium ${
          log.chain_valid
            ? "bg-green-100 text-green-800"
            : "bg-red-100 text-red-800"
        }`}>
          Chain: {log.chain_valid ? "Valid" : "BROKEN"}
        </span>
      </div>

      <div className="relative">
        <div className="absolute left-4 top-0 bottom-0 w-0.5 bg-gray-200" />
        <div className="space-y-3">
          {log.entries.map((entry) => (
            <div key={entry.id} className="relative pl-10">
              <div className="absolute left-2.5 top-2 w-3 h-3 rounded-full bg-slate-400 border-2 border-white" />
              <div className="bg-white border rounded-lg p-3">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-medium text-sm">{entry.action.replace(/_/g, " ")}</span>
                  <span className="text-xs text-gray-400">
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-gray-500">
                  <span>{entry.entity_type}/{entry.entity_id.slice(0, 8)}</span>
                  <span className="font-mono text-gray-400" title={entry.entry_hash}>
                    #{entry.entry_hash.slice(0, 12)}
                  </span>
                </div>
                {entry.details && (
                  <pre className="mt-2 text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto">
                    {JSON.stringify(entry.details, null, 2)}
                  </pre>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
