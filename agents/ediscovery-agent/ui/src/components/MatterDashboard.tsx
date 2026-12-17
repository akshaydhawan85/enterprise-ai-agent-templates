import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { listMatters } from "../api";
import type { Matter } from "../types";
import { PlusCircle, Briefcase, FileText, CheckCircle, Package } from "lucide-react";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  active: "bg-green-100 text-green-800",
  on_hold: "bg-yellow-100 text-yellow-800",
  closed: "bg-gray-100 text-gray-600",
  archived: "bg-blue-100 text-blue-800",
};

export default function MatterDashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ["matters"],
    queryFn: () => listMatters().then((r) => r.data),
  });
  const [filter, setFilter] = useState<string>("all");

  const matters = (data ?? []).filter(
    (m) => filter === "all" || m.status === filter
  );

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Matters</h2>
        <button className="flex items-center gap-1 bg-navy-900 text-white px-4 py-2 rounded hover:bg-navy-700 text-sm">
          <PlusCircle size={16} /> New Matter
        </button>
      </div>

      {/* Filters */}
      <div className="flex gap-2 mb-4">
        {["all", "active", "on_hold", "closed"].map((s) => (
          <button
            key={s}
            onClick={() => setFilter(s)}
            className={clsx(
              "px-3 py-1 rounded-full text-xs font-medium capitalize",
              filter === s ? "bg-navy-900 text-white" : "bg-gray-200 text-gray-600"
            )}
          >
            {s.replace("_", " ")}
          </button>
        ))}
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading matters...</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {matters.map((m) => (
            <Link
              key={m.id}
              to={`/matters/${m.id}/documents`}
              className="bg-white rounded-lg shadow p-5 hover:shadow-md transition-shadow border border-gray-100"
            >
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2">
                  <Briefcase size={18} className="text-navy-700" />
                  <h3 className="font-semibold text-sm">{m.name}</h3>
                </div>
                <span
                  className={clsx(
                    "text-[10px] px-2 py-0.5 rounded-full font-medium uppercase",
                    STATUS_COLORS[m.status] ?? "bg-gray-100"
                  )}
                >
                  {m.status}
                </span>
              </div>
              <p className="text-xs text-gray-500 mt-1">{m.matter_number}</p>
              {m.description && (
                <p className="text-xs text-gray-600 mt-2 line-clamp-2">{m.description}</p>
              )}
              <div className="flex gap-4 mt-4 text-xs text-gray-500">
                <span className="flex items-center gap-1">
                  <FileText size={12} /> {m.document_count} docs
                </span>
                <span className="flex items-center gap-1">
                  <CheckCircle size={12} /> {m.reviewed_count} reviewed
                </span>
                <span className="flex items-center gap-1">
                  <Package size={12} /> {m.produced_count} produced
                </span>
              </div>
              {m.issues.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-3">
                  {m.issues.slice(0, 3).map((issue) => (
                    <span key={issue} className="bg-legal-100 text-legal-700 text-[10px] px-2 py-0.5 rounded">
                      {issue}
                    </span>
                  ))}
                  {m.issues.length > 3 && (
                    <span className="text-[10px] text-gray-400">+{m.issues.length - 3} more</span>
                  )}
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
