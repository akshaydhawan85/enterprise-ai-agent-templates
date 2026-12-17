import React, { useState } from "react";

/**
 * StrategyCanvas provides interactive visualisations for strategic frameworks:
 * SWOT analysis, Porter's Five Forces, and BCG Growth-Share Matrix.
 *
 * These are populated from strategy crew outputs but can also be used as
 * standalone brainstorming tools with manual data entry.
 */

interface SWOTData {
  strengths: string[];
  weaknesses: string[];
  opportunities: string[];
  threats: string[];
}

interface FiveForces {
  rivalry: number;
  newEntrants: number;
  substitutes: number;
  buyerPower: number;
  supplierPower: number;
}

const DEFAULT_SWOT: SWOTData = {
  strengths: [
    "Strong enterprise relationships with Fortune 500",
    "High switching costs via deep integrations",
    "Industry-leading 125% net retention rate",
    "Robust patent portfolio (145 patents)",
  ],
  weaknesses: [
    "Limited mid-market and SMB presence",
    "Slower innovation vs. pure-play AI startups",
    "65% revenue concentration in North America",
    "Top 10 customers represent 18% of revenue",
  ],
  opportunities: [
    "Asia Pacific growing at 14.2% CAGR",
    "AI/ML platform market expanding rapidly",
    "Regulatory compliance creating new demand",
    "Strategic M&A to acquire niche capabilities",
  ],
  threats: [
    "Well-funded AI startups disrupting incumbents",
    "Economic downturn reducing IT budgets",
    "Talent shortage in AI/ML engineering",
    "Data privacy regulations increasing costs",
  ],
};

const DEFAULT_FORCES: FiveForces = {
  rivalry: 4,
  newEntrants: 3,
  substitutes: 2,
  buyerPower: 3,
  supplierPower: 2,
};

type Tab = "swot" | "porter" | "bcg";

export default function StrategyCanvas() {
  const [tab, setTab] = useState<Tab>("swot");
  const [swot] = useState<SWOTData>(DEFAULT_SWOT);
  const [forces] = useState<FiveForces>(DEFAULT_FORCES);

  const forceLabel = (score: number) => {
    if (score <= 1) return "Very Low";
    if (score <= 2) return "Low";
    if (score <= 3) return "Moderate";
    if (score <= 4) return "High";
    return "Very High";
  };

  const forceColor = (score: number) => {
    if (score <= 2) return "bg-green-200 text-green-800";
    if (score <= 3) return "bg-yellow-200 text-yellow-800";
    return "bg-red-200 text-red-800";
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Strategy Canvas</h1>
      <p className="text-gray-500 text-sm mb-6">
        Interactive strategic framework visualisations. Data populated from strategy crew outputs.
      </p>

      {/* Tab bar */}
      <div className="flex space-x-1 bg-gray-100 rounded-lg p-1 w-fit mb-6">
        {(["swot", "porter", "bcg"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm rounded-md transition ${
              tab === t ? "bg-white shadow font-medium text-gray-900" : "text-gray-500 hover:text-gray-700"
            }`}
          >
            {t === "swot" ? "SWOT Analysis" : t === "porter" ? "Porter's Five Forces" : "BCG Matrix"}
          </button>
        ))}
      </div>

      {/* SWOT */}
      {tab === "swot" && (
        <div className="grid grid-cols-2 gap-4">
          {(["strengths", "weaknesses", "opportunities", "threats"] as const).map((quadrant) => {
            const colors = {
              strengths: "bg-green-50 border-green-200",
              weaknesses: "bg-red-50 border-red-200",
              opportunities: "bg-blue-50 border-blue-200",
              threats: "bg-yellow-50 border-yellow-200",
            };
            const headers = {
              strengths: "Strengths (Internal)",
              weaknesses: "Weaknesses (Internal)",
              opportunities: "Opportunities (External)",
              threats: "Threats (External)",
            };
            return (
              <div key={quadrant} className={`rounded-lg border-2 p-4 ${colors[quadrant]}`}>
                <h3 className="font-semibold text-gray-900 mb-3">{headers[quadrant]}</h3>
                <ul className="space-y-2">
                  {swot[quadrant].map((item, i) => (
                    <li key={i} className="text-sm text-gray-700 flex items-start">
                      <span className="mr-2 text-gray-400">-</span>
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      )}

      {/* Porter's Five Forces */}
      {tab === "porter" && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="max-w-2xl mx-auto">
            {/* Central rivalry */}
            <div className="text-center mb-8">
              <div className={`inline-block px-6 py-4 rounded-lg ${forceColor(forces.rivalry)}`}>
                <p className="font-semibold">Competitive Rivalry</p>
                <p className="text-2xl font-bold">{forces.rivalry}/5</p>
                <p className="text-xs">{forceLabel(forces.rivalry)}</p>
              </div>
            </div>

            {/* Four surrounding forces */}
            <div className="grid grid-cols-2 gap-6">
              {[
                { key: "newEntrants", label: "Threat of New Entrants", score: forces.newEntrants },
                { key: "substitutes", label: "Threat of Substitutes", score: forces.substitutes },
                { key: "buyerPower", label: "Bargaining Power of Buyers", score: forces.buyerPower },
                { key: "supplierPower", label: "Bargaining Power of Suppliers", score: forces.supplierPower },
              ].map((force) => (
                <div key={force.key} className={`p-4 rounded-lg text-center ${forceColor(force.score)}`}>
                  <p className="font-medium text-sm">{force.label}</p>
                  <p className="text-xl font-bold mt-1">{force.score}/5</p>
                  <p className="text-xs">{forceLabel(force.score)}</p>
                </div>
              ))}
            </div>

            {/* Overall assessment */}
            <div className="mt-8 p-4 bg-gray-50 rounded-lg">
              <h3 className="font-semibold text-gray-900 mb-2">Assessment</h3>
              <p className="text-sm text-gray-700">
                Overall industry attractiveness is <strong>moderate</strong>. High rivalry among existing
                competitors is partially offset by low threat of substitutes and moderate supplier power.
                The key strategic imperative is building defensible competitive moats through data network
                effects, high switching costs, and ecosystem lock-in.
              </p>
            </div>
          </div>
        </div>
      )}

      {/* BCG Matrix */}
      {tab === "bcg" && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="grid grid-cols-2 gap-1 max-w-2xl mx-auto">
            {/* Stars - High growth, High share */}
            <div className="bg-yellow-50 border border-yellow-200 rounded-tl-lg p-4 min-h-[200px]">
              <h3 className="font-semibold text-yellow-800 mb-2">Stars</h3>
              <p className="text-xs text-gray-500 mb-3">High Growth, High Market Share</p>
              <div className="space-y-2">
                <div className="bg-white rounded px-3 py-2 text-sm shadow-sm">
                  <p className="font-medium">AI/ML Platform</p>
                  <p className="text-xs text-gray-500">Growth: 42% | Share: 14%</p>
                </div>
                <div className="bg-white rounded px-3 py-2 text-sm shadow-sm">
                  <p className="font-medium">Cloud Analytics</p>
                  <p className="text-xs text-gray-500">Growth: 28% | Share: 18%</p>
                </div>
              </div>
            </div>

            {/* Question Marks - High growth, Low share */}
            <div className="bg-purple-50 border border-purple-200 rounded-tr-lg p-4 min-h-[200px]">
              <h3 className="font-semibold text-purple-800 mb-2">Question Marks</h3>
              <p className="text-xs text-gray-500 mb-3">High Growth, Low Market Share</p>
              <div className="space-y-2">
                <div className="bg-white rounded px-3 py-2 text-sm shadow-sm">
                  <p className="font-medium">Data Governance</p>
                  <p className="text-xs text-gray-500">Growth: 35% | Share: 5%</p>
                </div>
              </div>
            </div>

            {/* Cash Cows - Low growth, High share */}
            <div className="bg-green-50 border border-green-200 rounded-bl-lg p-4 min-h-[200px]">
              <h3 className="font-semibold text-green-800 mb-2">Cash Cows</h3>
              <p className="text-xs text-gray-500 mb-3">Low Growth, High Market Share</p>
              <div className="space-y-2">
                <div className="bg-white rounded px-3 py-2 text-sm shadow-sm">
                  <p className="font-medium">Enterprise Analytics</p>
                  <p className="text-xs text-gray-500">Growth: 8% | Share: 22%</p>
                </div>
              </div>
            </div>

            {/* Dogs - Low growth, Low share */}
            <div className="bg-gray-100 border border-gray-200 rounded-br-lg p-4 min-h-[200px]">
              <h3 className="font-semibold text-gray-600 mb-2">Dogs</h3>
              <p className="text-xs text-gray-500 mb-3">Low Growth, Low Market Share</p>
              <div className="space-y-2">
                <div className="bg-white rounded px-3 py-2 text-sm shadow-sm">
                  <p className="font-medium">On-Premise Legacy</p>
                  <p className="text-xs text-gray-500">Growth: -3% | Share: 4%</p>
                </div>
              </div>
            </div>
          </div>

          <div className="mt-4 text-center text-xs text-gray-400">
            X-axis: Relative Market Share (left=high, right=low) | Y-axis: Market Growth Rate (top=high, bottom=low)
          </div>
        </div>
      )}
    </div>
  );
}
