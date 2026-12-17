import { useEffect, useState } from "react";
import type { Asset, AssetStatus } from "../types";
import { getAssets } from "../api";

interface Props {
  onSelectAsset: (id: string) => void;
}

const STATUS_COLORS: Record<AssetStatus, string> = {
  operational: "bg-green-100 text-green-800",
  degraded: "bg-yellow-100 text-yellow-800",
  warning: "bg-orange-100 text-orange-800",
  critical: "bg-red-100 text-red-800",
  down: "bg-gray-200 text-gray-800",
  maintenance: "bg-purple-100 text-purple-800",
  decommissioned: "bg-gray-100 text-gray-500",
};

function healthColor(h: number): string {
  if (h >= 80) return "text-green-600";
  if (h >= 60) return "text-yellow-600";
  if (h >= 40) return "text-orange-600";
  return "text-red-600";
}

export default function AssetDashboard({ onSelectAsset }: Props) {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<string>("");

  useEffect(() => {
    getAssets()
      .then(setAssets)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = filter
    ? assets.filter((a) => a.status === filter || a.asset_type === filter)
    : assets;

  const statusCounts = assets.reduce<Record<string, number>>((acc, a) => {
    acc[a.status] = (acc[a.status] || 0) + 1;
    return acc;
  }, {});

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Equipment Fleet Overview</h2>

      {/* Status summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3 mb-6">
        {(
          ["operational", "degraded", "warning", "critical", "down", "maintenance", "decommissioned"] as AssetStatus[]
        ).map((s) => (
          <button
            key={s}
            onClick={() => setFilter(filter === s ? "" : s)}
            className={`p-3 rounded-lg border text-center transition ${
              filter === s ? "ring-2 ring-brand-500" : ""
            } ${STATUS_COLORS[s]}`}
          >
            <div className="text-2xl font-bold">{statusCounts[s] || 0}</div>
            <div className="text-xs capitalize mt-1">{s}</div>
          </button>
        ))}
      </div>

      {loading && <p className="text-gray-500">Loading assets...</p>}
      {error && <p className="text-red-600">Error: {error}</p>}

      {/* Asset table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Asset</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Type</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Location</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Health</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Criticality</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Hours</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {filtered.map((asset) => (
              <tr
                key={asset.id}
                onClick={() => onSelectAsset(asset.id)}
                className="hover:bg-blue-50 cursor-pointer transition"
              >
                <td className="px-4 py-3">
                  <div className="font-medium text-sm">{asset.name}</div>
                  <div className="text-xs text-gray-500">{asset.asset_tag}</div>
                </td>
                <td className="px-4 py-3 text-sm capitalize">{asset.asset_type.replace("_", " ")}</td>
                <td className="px-4 py-3 text-sm">{asset.location}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[asset.status]}`}>
                    {asset.status}
                  </span>
                </td>
                <td className={`px-4 py-3 text-sm font-semibold ${healthColor(asset.health_index)}`}>
                  {asset.health_index.toFixed(0)}%
                </td>
                <td className="px-4 py-3 text-sm">
                  {"*".repeat(asset.criticality)}
                </td>
                <td className="px-4 py-3 text-sm text-gray-600">
                  {asset.operating_hours.toLocaleString()}h
                </td>
              </tr>
            ))}
            {filtered.length === 0 && !loading && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-gray-400">
                  No assets found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
