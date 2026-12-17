import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { risksApi } from "../api";
import type { RiskAssessment, RiskCategory } from "../types";

const RISK_LABELS: Record<RiskCategory, string> = {
  lost_circulation: "Lost Circulation",
  stuck_pipe: "Stuck Pipe",
  kick: "Kick / Well Control",
  wellbore_instability: "Wellbore Instability",
  equipment_failure: "Equipment Failure",
  h2s_exposure: "H2S Exposure",
  shallow_water_flow: "Shallow Water Flow",
  environmental: "Environmental",
};

const PROBABILITY_LABELS = ["", "Rare", "Unlikely", "Possible", "Likely", "Almost Certain"];
const CONSEQUENCE_LABELS = ["", "Negligible", "Minor", "Moderate", "Major", "Catastrophic"];

function riskColor(score: number): string {
  if (score >= 15) return "bg-red-500 text-white";
  if (score >= 10) return "bg-orange-400 text-white";
  if (score >= 5) return "bg-yellow-400 text-gray-900";
  return "bg-green-400 text-white";
}

function riskBorder(score: number): string {
  if (score >= 15) return "border-red-400";
  if (score >= 10) return "border-orange-400";
  if (score >= 5) return "border-yellow-400";
  return "border-green-400";
}

export default function RiskMatrix() {
  const { wellId } = useParams<{ wellId: string }>();
  const [risks, setRisks] = useState<RiskAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!wellId) return;
    setLoading(true);
    risksApi
      .list(wellId)
      .then(setRisks)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [wellId]);

  if (loading) return <div className="flex justify-center py-20"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" /></div>;
  if (error) return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">{error}</div>;

  // Build matrix placement
  const matrixCells: Record<string, RiskAssessment[]> = {};
  for (let p = 1; p <= 5; p++) {
    for (let c = 1; c <= 5; c++) {
      matrixCells[`${p}_${c}`] = [];
    }
  }
  risks.forEach((r) => {
    const key = `${r.probability}_${r.consequence}`;
    if (matrixCells[key]) matrixCells[key].push(r);
  });

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Risk Assessment</h2>
      <p className="text-sm text-gray-500 mb-6">{risks.length} risks identified</p>

      {/* 5x5 Risk Matrix */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 mb-6">
        <h3 className="font-semibold text-gray-900 mb-4">Risk Matrix (Probability x Consequence)</h3>
        <div className="overflow-x-auto">
          <table className="mx-auto">
            <thead>
              <tr>
                <th className="w-24" />
                {[1, 2, 3, 4, 5].map((c) => (
                  <th key={c} className="px-2 py-1 text-xs text-center text-gray-600 w-28">
                    {CONSEQUENCE_LABELS[c]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[5, 4, 3, 2, 1].map((p) => (
                <tr key={p}>
                  <td className="text-xs text-gray-600 text-right pr-2 font-medium">
                    {PROBABILITY_LABELS[p]}
                  </td>
                  {[1, 2, 3, 4, 5].map((c) => {
                    const score = p * c;
                    const cellRisks = matrixCells[`${p}_${c}`];
                    return (
                      <td key={c} className="p-1">
                        <div
                          className={`${riskColor(score)} rounded-lg p-2 min-h-[3rem] flex flex-col items-center justify-center gap-1`}
                        >
                          <span className="text-xs font-bold opacity-70">{score}</span>
                          {cellRisks.map((r) => (
                            <span
                              key={r.id}
                              className="bg-white/30 rounded px-1 text-[10px] font-medium leading-tight text-center"
                              title={RISK_LABELS[r.category]}
                            >
                              {RISK_LABELS[r.category].split(" ")[0]}
                            </span>
                          ))}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-center gap-6 mt-4 text-xs">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-green-400 rounded" /> Low (1-4)</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-yellow-400 rounded" /> Medium (5-9)</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-orange-400 rounded" /> High (10-14)</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500 rounded" /> Extreme (15-25)</span>
        </div>
      </div>

      {/* Risk register cards */}
      <div className="space-y-4">
        {risks.map((risk) => (
          <div
            key={risk.id}
            className={`bg-white rounded-xl shadow-sm border-l-4 border border-gray-200 p-5 ${riskBorder(risk.risk_score)}`}
          >
            <div className="flex items-start justify-between mb-3">
              <div>
                <h4 className="font-semibold text-gray-900">{RISK_LABELS[risk.category]}</h4>
                <p className="text-sm text-gray-500 mt-1">{risk.description}</p>
              </div>
              <div className={`px-3 py-1 rounded-full text-sm font-bold ${riskColor(risk.risk_score)}`}>
                {risk.risk_score}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-xs text-gray-500 mb-1">Probability</p>
                <p className="font-medium">{risk.probability}/5 - {PROBABILITY_LABELS[risk.probability]}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500 mb-1">Consequence</p>
                <p className="font-medium">{risk.consequence}/5 - {CONSEQUENCE_LABELS[risk.consequence]}</p>
              </div>
            </div>
            <div className="mt-3 pt-3 border-t border-gray-100">
              <p className="text-xs text-gray-500 mb-1">Mitigation</p>
              <p className="text-sm text-gray-700">{risk.mitigation}</p>
            </div>
          </div>
        ))}
        {risks.length === 0 && (
          <div className="text-center py-12 text-gray-500">
            No risk assessments yet. Run a risk analysis to identify drilling hazards.
          </div>
        )}
      </div>
    </div>
  );
}
