import { useState } from "react";
import type { ZoningDistrict } from "../types";

const ZONE_INFO: Record<string, { label: string; color: string; uses: string; height: string; far: string }> = {
  "R-1": { label: "Single Family Residential", color: "bg-green-100 border-green-400", uses: "Single family, ADU, home occupation", height: "35 ft", far: "0.4" },
  "R-2": { label: "Two-Family Residential", color: "bg-green-200 border-green-500", uses: "Single family, duplex, ADU", height: "35 ft", far: "0.5" },
  "R-3": { label: "Multi-Family Residential", color: "bg-green-300 border-green-600", uses: "Single/multi-family, ADU", height: "45 ft", far: "0.75" },
  "R-4": { label: "High Density Residential", color: "bg-green-400 border-green-700", uses: "All residential, conditional retail", height: "55 ft", far: "1.5" },
  "C-1": { label: "Neighborhood Commercial", color: "bg-blue-100 border-blue-400", uses: "Retail, office, restaurant", height: "45 ft", far: "1.0" },
  "C-2": { label: "Community Commercial", color: "bg-blue-200 border-blue-500", uses: "Retail, office, hotel", height: "55 ft", far: "2.0" },
  "C-3": { label: "Regional Commercial", color: "bg-blue-300 border-blue-600", uses: "All commercial, entertainment", height: "65 ft", far: "3.0" },
  "M-1": { label: "Light Industrial", color: "bg-yellow-100 border-yellow-400", uses: "Light industrial, warehouse, office", height: "45 ft", far: "1.0" },
  "M-2": { label: "Heavy Industrial", color: "bg-yellow-200 border-yellow-500", uses: "All industrial, warehouse", height: "55 ft", far: "1.0" },
  "PD": { label: "Planned Development", color: "bg-purple-100 border-purple-400", uses: "Mixed (conditional)", height: "55 ft", far: "1.5" },
  "OS": { label: "Open Space", color: "bg-emerald-100 border-emerald-400", uses: "Park, recreation, agriculture", height: "25 ft", far: "0.1" },
  "MU": { label: "Mixed Use", color: "bg-indigo-100 border-indigo-400", uses: "Residential + commercial", height: "65 ft", far: "3.0" },
};

export default function ZoningMap() {
  const [selected, setSelected] = useState<ZoningDistrict | "">("");

  const zone = selected ? ZONE_INFO[selected] : null;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Zoning District Map</h2>

      <div className="grid grid-cols-3 gap-6">
        {/* Zone selector */}
        <div className="col-span-1 space-y-3">
          <h3 className="text-sm font-semibold text-gray-600 uppercase">Districts</h3>
          {Object.entries(ZONE_INFO).map(([code, info]) => (
            <button
              key={code}
              onClick={() => setSelected(code as ZoningDistrict)}
              className={`w-full text-left px-3 py-2 rounded border text-sm transition ${info.color} ${selected === code ? "ring-2 ring-gov-500" : "opacity-70 hover:opacity-100"}`}
            >
              <span className="font-bold">{code}</span> - {info.label}
            </button>
          ))}
        </div>

        {/* Zone details */}
        <div className="col-span-2">
          {zone ? (
            <div className="bg-white rounded-lg shadow p-6">
              <h3 className="text-xl font-bold text-gov-800 mb-4">{selected} - {zone.label}</h3>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-gray-500">Permitted Uses</p>
                  <p className="font-medium">{zone.uses}</p>
                </div>
                <div>
                  <p className="text-gray-500">Max Height</p>
                  <p className="font-medium">{zone.height}</p>
                </div>
                <div>
                  <p className="text-gray-500">Max FAR</p>
                  <p className="font-medium">{zone.far}</p>
                </div>
                <div>
                  <p className="text-gray-500">Setbacks</p>
                  <p className="font-medium">See zoning code for details</p>
                </div>
              </div>

              <div className="mt-6 p-4 bg-gov-50 rounded border border-gov-200">
                <p className="text-sm text-gov-700">
                  For detailed dimensional standards including setbacks, lot coverage, and parking
                  requirements, use the AI-powered zoning compliance checker in the application workflow.
                </p>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-lg shadow p-12 text-center text-gray-400">
              <p>Select a zoning district to view details</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
