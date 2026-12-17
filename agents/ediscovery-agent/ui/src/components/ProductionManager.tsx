import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { listProductions } from "../api";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-100 text-gray-600",
  preparing: "bg-blue-100 text-blue-700",
  qc_review: "bg-yellow-100 text-yellow-700",
  finalized: "bg-green-100 text-green-700",
  delivered: "bg-purple-100 text-purple-700",
};

export default function ProductionManager() {
  const { matterId } = useParams<{ matterId: string }>();
  const { data: productions, isLoading } = useQuery({
    queryKey: ["productions", matterId],
    queryFn: () => listProductions(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">Productions</h2>
        <button className="bg-navy-900 text-white px-4 py-2 rounded text-sm">New Production</button>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading productions...</p>
      ) : (
        <div className="space-y-4">
          {(productions ?? []).map((prod) => (
            <div key={prod.id} className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="font-semibold">{prod.name}</h3>
                  <p className="text-xs text-gray-500">
                    {prod.bates_prefix}{String(prod.bates_start).padStart(7, "0")}
                    {prod.bates_end ? ` - ${prod.bates_prefix}${String(prod.bates_end).padStart(7, "0")}` : ""}
                  </p>
                </div>
                <span className={clsx("text-xs px-2 py-1 rounded-full uppercase font-medium", STATUS_COLORS[prod.status] ?? "bg-gray-100")}>
                  {prod.status.replace("_", " ")}
                </span>
              </div>
              <div className="grid grid-cols-4 gap-4 text-xs">
                <div>
                  <p className="text-gray-500">Documents</p>
                  <p className="font-semibold text-lg">{prod.total_documents.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-gray-500">Pages</p>
                  <p className="font-semibold text-lg">{prod.total_pages.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-gray-500">Format</p>
                  <p className="font-medium">{prod.production_format}</p>
                </div>
                <div>
                  <p className="text-gray-500">Load File</p>
                  <p className="font-medium">{prod.load_file_format.replace("_", " ")}</p>
                </div>
              </div>
              {prod.delivered_to && (
                <p className="text-xs text-gray-500 mt-3">
                  Delivered to {prod.delivered_to} on {prod.delivered_at ? new Date(prod.delivered_at).toLocaleDateString() : ""}
                </p>
              )}
              <div className="flex gap-2 mt-4">
                {prod.status === "draft" && <button className="text-xs border rounded px-3 py-1 hover:bg-gray-50">Add Documents</button>}
                {prod.status === "preparing" && <button className="text-xs border rounded px-3 py-1 hover:bg-gray-50">Finalize</button>}
                {prod.status === "finalized" && <button className="text-xs border rounded px-3 py-1 hover:bg-gray-50">Download Load File</button>}
              </div>
            </div>
          ))}
          {productions?.length === 0 && (
            <p className="text-center text-gray-400 py-8">No productions created</p>
          )}
        </div>
      )}
    </div>
  );
}
