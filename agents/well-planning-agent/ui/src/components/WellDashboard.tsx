import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useWells } from "../hooks/useWells";
import type { Well, WellStatus, WellType } from "../types";

const STATUS_COLORS: Record<WellStatus, string> = {
  planning: "bg-blue-100 text-blue-800",
  approved: "bg-indigo-100 text-indigo-800",
  drilling: "bg-yellow-100 text-yellow-800",
  completing: "bg-orange-100 text-orange-800",
  producing: "bg-green-100 text-green-800",
  suspended: "bg-gray-100 text-gray-800",
  plugged: "bg-red-100 text-red-800",
};

const WELL_TYPE_LABELS: Record<WellType, string> = {
  vertical: "Vertical",
  deviated_s: "S-Curve",
  deviated_j: "J-Curve",
  horizontal: "Horizontal",
  extended_reach: "ERD",
  multilateral: "Multilateral",
};

export default function WellDashboard() {
  const { wells, total, loading, error, fetchWells } = useWells();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");

  useEffect(() => {
    fetchWells({ search: search || undefined, status: statusFilter || undefined });
  }, [search, statusFilter]);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Well Programs</h2>
          <p className="text-sm text-gray-500 mt-1">{total} wells in database</p>
        </div>
        <button className="px-4 py-2 bg-petroleum-600 text-white rounded-lg hover:bg-petroleum-700 text-sm font-medium">
          + New Well
        </button>
      </div>

      {/* Filters */}
      <div className="flex gap-4 mb-6">
        <input
          type="text"
          placeholder="Search wells..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 px-4 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-petroleum-500 focus:border-transparent"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-4 py-2 border border-gray-300 rounded-lg text-sm"
        >
          <option value="">All Statuses</option>
          <option value="planning">Planning</option>
          <option value="approved">Approved</option>
          <option value="drilling">Drilling</option>
          <option value="producing">Producing</option>
        </select>
      </div>

      {/* Error state */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4 mb-6">
          {error}
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" />
        </div>
      )}

      {/* Well cards grid */}
      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {wells.map((well) => (
            <WellCard key={well.id} well={well} />
          ))}
          {wells.length === 0 && (
            <div className="col-span-full text-center py-12 text-gray-500">
              No wells found. Create your first well program to get started.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function WellCard({ well }: { well: Well }) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-3">
        <div>
          <h3 className="font-semibold text-gray-900">{well.name}</h3>
          <p className="text-xs text-gray-500">{well.api_number || "API pending"}</p>
        </div>
        <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[well.status]}`}>
          {well.status}
        </span>
      </div>

      <div className="space-y-2 text-sm text-gray-600 mb-4">
        <div className="flex justify-between">
          <span>Type</span>
          <span className="font-medium text-gray-900">{WELL_TYPE_LABELS[well.well_type]}</span>
        </div>
        <div className="flex justify-between">
          <span>Field</span>
          <span className="font-medium text-gray-900">{well.field_name}</span>
        </div>
        <div className="flex justify-between">
          <span>Total Depth</span>
          <span className="font-medium text-gray-900">{well.total_depth_md_ft.toLocaleString()} ft MD</span>
        </div>
        <div className="flex justify-between">
          <span>TVD</span>
          <span className="font-medium text-gray-900">{well.total_depth_tvd_ft.toLocaleString()} ft</span>
        </div>
        <div className="flex justify-between">
          <span>Location</span>
          <span className="font-medium text-gray-900">
            {well.state}, {well.country}
          </span>
        </div>
      </div>

      {/* Navigation links */}
      <div className="flex flex-wrap gap-2 pt-3 border-t border-gray-100">
        <NavChip to={`/wells/${well.id}/trajectory`} label="Trajectory" />
        <NavChip to={`/wells/${well.id}/casing`} label="Casing" />
        <NavChip to={`/wells/${well.id}/mud`} label="Mud" />
        <NavChip to={`/wells/${well.id}/costs`} label="Costs" />
        <NavChip to={`/wells/${well.id}/risks`} label="Risks" />
        <NavChip to={`/wells/${well.id}/formation`} label="Formation" />
      </div>
    </div>
  );
}

function NavChip({ to, label }: { to: string; label: string }) {
  return (
    <Link
      to={to}
      className="px-2.5 py-1 bg-gray-100 text-gray-700 rounded-md text-xs font-medium hover:bg-petroleum-100 hover:text-petroleum-700 transition-colors"
    >
      {label}
    </Link>
  );
}
