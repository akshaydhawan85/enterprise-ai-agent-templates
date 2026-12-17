import { useParams } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import { getAuditTrail, verifyAuditChain } from "../api";

export default function AuditLog() {
  const { matterId } = useParams<{ matterId: string }>();

  const { data: entries, isLoading } = useQuery({
    queryKey: ["audit", matterId],
    queryFn: () => getAuditTrail(matterId!, 200).then((r) => r.data),
    enabled: !!matterId,
  });

  const verifyMut = useMutation({
    mutationFn: () => verifyAuditChain(matterId!).then((r) => r.data),
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">Audit Trail</h2>
        <div className="flex gap-2">
          <button
            onClick={() => verifyMut.mutate()}
            className="border rounded px-3 py-2 text-sm hover:bg-gray-50"
          >
            {verifyMut.isPending ? "Verifying..." : "Verify Chain Integrity"}
          </button>
          <button className="bg-navy-900 text-white px-4 py-2 rounded text-sm">
            Defensibility Report
          </button>
        </div>
      </div>

      {/* Chain verification result */}
      {verifyMut.data && (
        <div className={`rounded-lg p-3 mb-4 text-sm ${(verifyMut.data as any).chain_valid ? "bg-green-50 text-green-800 border border-green-200" : "bg-red-50 text-red-800 border border-red-200"}`}>
          {(verifyMut.data as any).chain_valid
            ? `Audit chain integrity verified. ${(verifyMut.data as any).entries_checked} entries checked.`
            : `CHAIN INTEGRITY FAILURE. ${(verifyMut.data as any).errors?.length ?? 0} errors found.`}
        </div>
      )}

      {isLoading ? (
        <p className="text-gray-500">Loading audit trail...</p>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left">Timestamp</th>
                <th className="px-3 py-2 text-left">Action</th>
                <th className="px-3 py-2 text-left">Entity</th>
                <th className="px-3 py-2 text-left">User</th>
                <th className="px-3 py-2 text-left">Details</th>
                <th className="px-3 py-2 text-left">Chain Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {(entries ?? []).map((entry) => (
                <tr key={entry.id} className="hover:bg-gray-50">
                  <td className="px-3 py-2 whitespace-nowrap">{new Date(entry.timestamp).toLocaleString()}</td>
                  <td className="px-3 py-2">
                    <span className="bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded">{entry.action.replace(/_/g, " ")}</span>
                  </td>
                  <td className="px-3 py-2">{entry.entity_type}</td>
                  <td className="px-3 py-2 font-mono">{entry.user_id.slice(0, 8)}...</td>
                  <td className="px-3 py-2 max-w-[200px] truncate">{JSON.stringify(entry.details)}</td>
                  <td className="px-3 py-2 font-mono text-[10px]">{entry.chain_hash.slice(0, 16)}...</td>
                </tr>
              ))}
            </tbody>
          </table>
          {entries?.length === 0 && (
            <p className="text-center text-gray-400 py-8">No audit entries</p>
          )}
        </div>
      )}
    </div>
  );
}
