import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { engineeringApi } from "../api";
import type { MudProgram as MudProgramType, MudType } from "../types";

const MUD_LABELS: Record<MudType, string> = { wbm: "Water-Based", obm: "Oil-Based", sbm: "Synthetic-Based" };
const MUD_COLORS: Record<MudType, string> = { wbm: "#3B82F6", obm: "#F59E0B", sbm: "#10B981" };

export default function MudProgram() {
  const { wellId } = useParams<{ wellId: string }>();
  const [programs, setPrograms] = useState<MudProgramType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!wellId) return;
    setLoading(true);
    engineeringApi
      .listMud(wellId)
      .then(setPrograms)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [wellId]);

  if (loading) return <div className="flex justify-center py-20"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" /></div>;
  if (error) return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">{error}</div>;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Mud Program</h2>
      <p className="text-sm text-gray-500 mb-6">{programs.length} hole sections defined</p>

      {/* Mud Weight Window Visual */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 mb-6">
        <h3 className="font-semibold text-gray-900 mb-4">Mud Weight Window Summary</h3>
        <div className="space-y-4">
          {programs.map((prog) => {
            const pp = prog.pore_pressure_ppg ?? 8.6;
            const fg = prog.frac_gradient_ppg ?? 14.5;
            const mw = prog.mud_weight_ppg;
            const ecd = prog.ecd_ppg ?? mw + 0.3;
            const minVal = Math.min(pp - 1, 7);
            const maxVal = Math.max(fg + 1, 18);
            const range = maxVal - minVal;
            const pctPP = ((pp - minVal) / range) * 100;
            const pctFG = ((fg - minVal) / range) * 100;
            const pctMW = ((mw - minVal) / range) * 100;
            const pctECD = ((ecd - minVal) / range) * 100;

            return (
              <div key={prog.id}>
                <div className="flex items-center justify-between text-sm mb-1">
                  <span className="font-medium">{prog.hole_section}</span>
                  <span className="text-gray-500">
                    {prog.depth_from_ft.toLocaleString()} - {prog.depth_to_ft.toLocaleString()} ft
                  </span>
                </div>
                <div className="relative h-8 bg-gray-100 rounded-full overflow-hidden">
                  {/* Safe window */}
                  <div
                    className="absolute top-0 h-full bg-green-100"
                    style={{ left: `${pctPP}%`, width: `${pctFG - pctPP}%` }}
                  />
                  {/* Pore pressure marker */}
                  <div
                    className="absolute top-0 h-full w-0.5 bg-red-500"
                    style={{ left: `${pctPP}%` }}
                    title={`PP: ${pp} ppg`}
                  />
                  {/* Frac gradient marker */}
                  <div
                    className="absolute top-0 h-full w-0.5 bg-orange-500"
                    style={{ left: `${pctFG}%` }}
                    title={`FG: ${fg} ppg`}
                  />
                  {/* Mud weight marker */}
                  <div
                    className="absolute top-0 h-full w-1 rounded"
                    style={{ left: `${pctMW}%`, backgroundColor: MUD_COLORS[prog.mud_type] }}
                    title={`MW: ${mw} ppg`}
                  />
                  {/* ECD marker */}
                  <div
                    className="absolute top-0 h-full w-0.5 border-l-2 border-dashed border-purple-500"
                    style={{ left: `${pctECD}%` }}
                    title={`ECD: ${ecd} ppg`}
                  />
                </div>
                <div className="flex justify-between text-xs text-gray-500 mt-1">
                  <span>PP: {pp} ppg</span>
                  <span className="font-medium" style={{ color: MUD_COLORS[prog.mud_type] }}>
                    MW: {mw} ppg ({MUD_LABELS[prog.mud_type]})
                  </span>
                  <span>FG: {fg} ppg</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {programs.map((prog) => (
          <div key={prog.id} className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-3 h-3 rounded-full" style={{ backgroundColor: MUD_COLORS[prog.mud_type] }} />
              <h4 className="font-semibold text-gray-900">{prog.hole_section}</h4>
              <span className="ml-auto px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-700">
                {MUD_LABELS[prog.mud_type]}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-sm">
              <PropRow label="Depth Range" value={`${prog.depth_from_ft.toLocaleString()} - ${prog.depth_to_ft.toLocaleString()} ft`} />
              <PropRow label="Mud Weight" value={`${prog.mud_weight_ppg} ppg`} />
              <PropRow label="ECD" value={prog.ecd_ppg ? `${prog.ecd_ppg} ppg` : "N/A"} />
              <PropRow label="PV/YP" value={`${(prog.properties as Record<string, number>)?.plastic_viscosity ?? "-"} / ${(prog.properties as Record<string, number>)?.yield_point ?? "-"}`} />
            </div>
          </div>
        ))}
        {programs.length === 0 && (
          <div className="col-span-full text-center py-12 text-gray-500">
            No mud programs defined. Create a program for each hole section.
          </div>
        )}
      </div>
    </div>
  );
}

function PropRow({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-gray-500">{label}</p>
      <p className="font-medium text-gray-900">{value}</p>
    </div>
  );
}
