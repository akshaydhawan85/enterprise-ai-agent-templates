import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { engineeringApi } from "../api";
import type { CasingDesign } from "../types";

const CASING_COLORS: Record<string, string> = {
  conductor: "#9CA3AF",
  surface: "#3B82F6",
  intermediate: "#F59E0B",
  production: "#10B981",
  liner: "#8B5CF6",
};

export default function CasingSchematic() {
  const { wellId } = useParams<{ wellId: string }>();
  const [casings, setCasings] = useState<CasingDesign[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!wellId) return;
    setLoading(true);
    engineeringApi
      .listCasing(wellId)
      .then(setCasings)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [wellId]);

  if (loading) return <div className="flex justify-center py-20"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" /></div>;
  if (error) return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">{error}</div>;

  const maxDepth = Math.max(...casings.map((c) => c.setting_depth_md_ft), 1);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Casing Design</h2>
      <p className="text-sm text-gray-500 mb-6">{casings.length} casing strings designed</p>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Schematic visualization */}
        <div className="lg:col-span-1 bg-white rounded-xl shadow-sm border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-900 mb-4">Wellbore Schematic</h3>
          <div className="relative" style={{ height: 500 }}>
            <div className="absolute inset-0 flex flex-col items-center">
              {/* Wellhead */}
              <div className="w-24 h-4 bg-gray-700 rounded-t" />
              {/* Casing strings (concentric, widest = shallowest) */}
              {casings
                .sort((a, b) => a.setting_depth_md_ft - b.setting_depth_md_ft)
                .map((casing, i) => {
                  const heightPct = (casing.setting_depth_md_ft / maxDepth) * 85;
                  const widthPct = 90 - i * 15;
                  return (
                    <div
                      key={casing.id}
                      className="absolute rounded-b"
                      style={{
                        top: 16,
                        left: `${(100 - widthPct) / 2}%`,
                        width: `${widthPct}%`,
                        height: `${heightPct}%`,
                        borderLeft: `3px solid ${CASING_COLORS[casing.casing_type] || "#666"}`,
                        borderRight: `3px solid ${CASING_COLORS[casing.casing_type] || "#666"}`,
                        borderBottom: `3px solid ${CASING_COLORS[casing.casing_type] || "#666"}`,
                      }}
                    >
                      <span
                        className="absolute -right-2 text-xs font-medium whitespace-nowrap"
                        style={{
                          bottom: -4,
                          transform: "translateX(100%)",
                          color: CASING_COLORS[casing.casing_type] || "#666",
                        }}
                      >
                        {casing.outer_diameter_in}" {casing.grade} @ {casing.setting_depth_md_ft.toLocaleString()} ft
                      </span>
                    </div>
                  );
                })}
            </div>
          </div>
        </div>

        {/* Design details table */}
        <div className="lg:col-span-2 space-y-4">
          {casings.map((casing) => (
            <CasingCard key={casing.id} casing={casing} />
          ))}
          {casings.length === 0 && (
            <div className="text-center py-12 text-gray-500">
              No casing designs yet. Create a casing string to begin.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function CasingCard({ casing }: { casing: CasingDesign }) {
  const sfColor = (sf: number, min: number) => (sf >= min ? "text-green-700" : "text-red-700");

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <div className="flex items-center gap-3 mb-4">
        <div
          className="w-4 h-4 rounded"
          style={{ backgroundColor: CASING_COLORS[casing.casing_type] || "#666" }}
        />
        <h4 className="font-semibold text-gray-900 capitalize">{casing.casing_type} Casing</h4>
        <span className="ml-auto text-sm text-gray-500">
          {casing.outer_diameter_in}" {casing.weight_lb_per_ft} lb/ft {casing.grade}
        </span>
      </div>

      <div className="grid grid-cols-3 gap-4 text-sm">
        <div>
          <p className="text-gray-500 text-xs mb-1">Setting Depth</p>
          <p className="font-semibold">{casing.setting_depth_md_ft.toLocaleString()} ft MD</p>
          <p className="text-gray-500">{casing.setting_depth_tvd_ft.toLocaleString()} ft TVD</p>
        </div>
        <div>
          <p className="text-gray-500 text-xs mb-1">Burst Rating</p>
          <p className="font-semibold">{casing.burst_rating_psi.toLocaleString()} psi</p>
          <p className={`font-medium ${sfColor(casing.burst_safety_factor, 1.1)}`}>
            SF: {casing.burst_safety_factor.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-gray-500 text-xs mb-1">Collapse Rating</p>
          <p className="font-semibold">{casing.collapse_rating_psi.toLocaleString()} psi</p>
          <p className={`font-medium ${sfColor(casing.collapse_safety_factor, 1.0)}`}>
            SF: {casing.collapse_safety_factor.toFixed(2)}
          </p>
        </div>
      </div>

      <div className="mt-3 pt-3 border-t border-gray-100 grid grid-cols-3 gap-4 text-sm">
        <div>
          <p className="text-gray-500 text-xs mb-1">Tensile Rating</p>
          <p className="font-semibold">{casing.tensile_rating_lbs.toLocaleString()} lbs</p>
          <p className={`font-medium ${sfColor(casing.tension_safety_factor, 1.6)}`}>
            SF: {casing.tension_safety_factor.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-gray-500 text-xs mb-1">Cement Top</p>
          <p className="font-semibold">
            {casing.cement_top_md_ft != null ? `${casing.cement_top_md_ft.toLocaleString()} ft` : "Surface"}
          </p>
        </div>
        <div>
          <p className="text-gray-500 text-xs mb-1">Connection</p>
          <p className="font-semibold">BTC</p>
        </div>
      </div>
    </div>
  );
}
