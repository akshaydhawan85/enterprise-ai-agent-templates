import React from "react";

interface RiskCell {
  vendor: string;
  financial: number;
  geopolitical: number;
  concentration: number;
  operational: number;
  esg: number;
  composite: number;
  level: string;
}

const DEMO_RISKS: RiskCell[] = [
  { vendor: "SteelCorp International", financial: 18, geopolitical: 15, concentration: 45, operational: 22, esg: 10, composite: 23.1, level: "low" },
  { vendor: "Pacific Components Ltd", financial: 35, geopolitical: 52, concentration: 30, operational: 40, esg: 25, composite: 37.5, level: "low" },
  { vendor: "Shanghai MFG Co", financial: 50, geopolitical: 68, concentration: 72, operational: 45, esg: 55, composite: 57.6, level: "medium" },
  { vendor: "BudgetSupply Co", financial: 78, geopolitical: 25, concentration: 55, operational: 65, esg: 70, composite: 59.1, level: "medium" },
  { vendor: "QuickParts Turkey", financial: 42, geopolitical: 75, concentration: 80, operational: 50, esg: 35, composite: 56.2, level: "medium" },
  { vendor: "Reliable GmbH", financial: 12, geopolitical: 10, concentration: 20, operational: 15, esg: 8, composite: 13.6, level: "minimal" },
];

function riskColor(score: number): string {
  if (score >= 80) return "bg-red-600 text-white";
  if (score >= 60) return "bg-red-400 text-white";
  if (score >= 40) return "bg-yellow-400 text-gray-900";
  if (score >= 20) return "bg-green-300 text-gray-900";
  return "bg-green-500 text-white";
}

function levelBadge(level: string): string {
  const map: Record<string, string> = {
    critical: "bg-red-100 text-red-700",
    high: "bg-red-50 text-red-600",
    medium: "bg-yellow-100 text-yellow-700",
    low: "bg-green-100 text-green-700",
    minimal: "bg-green-50 text-green-600",
  };
  return map[level] || "bg-gray-100 text-gray-700";
}

const DIMENSIONS = ["financial", "geopolitical", "concentration", "operational", "esg"] as const;

export default function RiskHeatmap() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Supplier Risk Heatmap</h2>
        <p className="text-sm text-gray-500 mt-1">Multi-dimensional risk assessment across the vendor portfolio</p>
      </div>

      {/* Legend */}
      <div className="flex gap-3 items-center">
        <span className="text-xs text-gray-500">Risk Scale:</span>
        {[
          { label: "Minimal (0-19)", color: "bg-green-500" },
          { label: "Low (20-39)", color: "bg-green-300" },
          { label: "Medium (40-59)", color: "bg-yellow-400" },
          { label: "High (60-79)", color: "bg-red-400" },
          { label: "Critical (80-100)", color: "bg-red-600" },
        ].map((l) => (
          <div key={l.label} className="flex items-center gap-1">
            <div className={`w-4 h-4 rounded ${l.color}`} />
            <span className="text-xs text-gray-600">{l.label}</span>
          </div>
        ))}
      </div>

      {/* Heatmap table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Vendor</th>
              {DIMENSIONS.map((d) => (
                <th key={d} className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">{d}</th>
              ))}
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Composite</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Level</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {DEMO_RISKS.sort((a, b) => b.composite - a.composite).map((r) => (
              <tr key={r.vendor} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium">{r.vendor}</td>
                {DIMENSIONS.map((d) => (
                  <td key={d} className="px-2 py-2 text-center">
                    <span className={`inline-block w-12 py-1 rounded text-xs font-bold ${riskColor(r[d])}`}>
                      {r[d]}
                    </span>
                  </td>
                ))}
                <td className="px-4 py-3 text-center font-bold">{r.composite}</td>
                <td className="px-4 py-3 text-center">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${levelBadge(r.level)}`}>
                    {r.level}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Risk mitigation alerts */}
      <div className="space-y-3">
        <h3 className="font-semibold text-gray-700">Critical Risk Alerts</h3>
        {[
          { vendor: "Shanghai MFG Co", risk: "Concentration risk at 72/100 - 80% of PCB category spend. Qualify alternative in Vietnam or Taiwan.", severity: "high" },
          { vendor: "QuickParts Turkey", risk: "Geopolitical risk at 75/100 and sole-source concentration at 80/100. Develop secondary source.", severity: "high" },
          { vendor: "BudgetSupply Co", risk: "Financial distress (Z-score 1.4). Monitor quarterly financials and prepare exit strategy.", severity: "medium" },
        ].map((alert, i) => (
          <div key={i} className={`p-4 rounded-lg border ${alert.severity === "high" ? "bg-red-50 border-red-200" : "bg-yellow-50 border-yellow-200"}`}>
            <p className="text-sm font-medium text-gray-900">{alert.vendor}</p>
            <p className="text-sm text-gray-700 mt-1">{alert.risk}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
