import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getPrivilegeLog } from "../api";

export default function PrivilegeLog() {
  const { matterId } = useParams<{ matterId: string }>();
  const { data: entries, isLoading } = useQuery({
    queryKey: ["privilege-log", matterId],
    queryFn: () => getPrivilegeLog(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">Privilege Log</h2>
        <button className="bg-navy-900 text-white px-4 py-2 rounded text-sm">Export CSV</button>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading privilege log...</p>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left">Bates Range</th>
                <th className="px-3 py-2 text-left">Date</th>
                <th className="px-3 py-2 text-left">From</th>
                <th className="px-3 py-2 text-left">To</th>
                <th className="px-3 py-2 text-left">CC</th>
                <th className="px-3 py-2 text-left">Subject</th>
                <th className="px-3 py-2 text-left">Type</th>
                <th className="px-3 py-2 text-left">Privilege Basis</th>
                <th className="px-3 py-2 text-left">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {(entries ?? []).map((e) => (
                <tr key={e.id} className="hover:bg-gray-50">
                  <td className="px-3 py-2 font-mono whitespace-nowrap">
                    {e.bates_begin ?? "N/A"} - {e.bates_end ?? "N/A"}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap">{e.doc_date ? new Date(e.doc_date).toLocaleDateString() : ""}</td>
                  <td className="px-3 py-2">{e.doc_from}</td>
                  <td className="px-3 py-2">{e.doc_to}</td>
                  <td className="px-3 py-2">{e.doc_cc}</td>
                  <td className="px-3 py-2 max-w-[200px] truncate">{e.subject}</td>
                  <td className="px-3 py-2">{e.doc_type}</td>
                  <td className="px-3 py-2">
                    {e.privilege_basis.map((b) => (
                      <span key={b} className="bg-purple-100 text-purple-800 px-1.5 py-0.5 rounded mr-1">
                        {b.replace("_", " ")}
                      </span>
                    ))}
                  </td>
                  <td className="px-3 py-2 max-w-[300px] truncate">{e.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {entries?.length === 0 && (
            <p className="text-center text-gray-400 py-8">No privilege log entries</p>
          )}
        </div>
      )}
    </div>
  );
}
