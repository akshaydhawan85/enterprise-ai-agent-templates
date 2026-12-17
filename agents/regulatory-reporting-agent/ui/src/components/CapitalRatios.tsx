import React from "react";

const RATIOS = {
  cet1_ratio: 0.128,
  tier1_ratio: 0.142,
  total_capital_ratio: 0.163,
  leverage_ratio: 0.082,
};

const MINIMUMS = {
  cet1: 0.045,
  tier1: 0.06,
  total_capital: 0.08,
  leverage: 0.03,
};

const BUFFERS = {
  conservation: 0.025,
  countercyclical: 0.0,
  gsib_surcharge: 0.02,
  stress_capital: 0.025,
};

const RWA_BREAKDOWN = [
  { category: "Government Bonds", exposure: 10000, rw: "0%", rwa: 0 },
  { category: "Bank Exposures", exposure: 5000, rw: "20%", rwa: 1000 },
  { category: "Residential Mortgages", exposure: 15000, rw: "50%", rwa: 7500 },
  { category: "Corporate Loans", exposure: 18000, rw: "100%", rwa: 18000 },
  { category: "Subprime", exposure: 500, rw: "150%", rwa: 750 },
  { category: "Other Assets", exposure: 3000, rw: "100%", rwa: 3000 },
];

function RatioBar({ label, ratio, minimum, buffer }: { label: string; ratio: number; minimum: number; buffer: number }) {
  const pct = ratio * 100;
  const minPct = minimum * 100;
  const bufPct = (minimum + buffer) * 100;
  const maxScale = Math.max(pct + 2, bufPct + 2, 20);
  const surplus = pct - bufPct;

  return (
    <div className="mb-6">
      <div className="flex justify-between items-end mb-2">
        <div>
          <p className="font-medium text-gray-900">{label}</p>
          <p className="text-2xl font-bold text-regulatory-700">{pct.toFixed(1)}%</p>
        </div>
        <div className="text-right text-sm">
          <p className={`font-medium ${surplus >= 0 ? "text-green-600" : "text-red-600"}`}>
            {surplus >= 0 ? "+" : ""}{surplus.toFixed(1)}% {surplus >= 0 ? "surplus" : "deficit"}
          </p>
          <p className="text-gray-400">vs {bufPct.toFixed(1)}% (min + buffer)</p>
        </div>
      </div>
      <div className="relative h-6 bg-gray-100 rounded-full overflow-hidden">
        <div className="absolute h-full bg-regulatory-500 rounded-full" style={{ width: `${(pct / maxScale) * 100}%` }} />
        <div className="absolute h-full border-r-2 border-red-500" style={{ left: `${(minPct / maxScale) * 100}%` }} title={`Minimum: ${minPct}%`} />
        <div className="absolute h-full border-r-2 border-yellow-500 border-dashed" style={{ left: `${(bufPct / maxScale) * 100}%` }} title={`Min + Buffer: ${bufPct}%`} />
      </div>
      <div className="flex justify-between text-xs text-gray-400 mt-1">
        <span>0%</span>
        <span className="text-red-500">Min: {minPct}%</span>
        <span className="text-yellow-600">+Buffer: {bufPct.toFixed(1)}%</span>
        <span>{maxScale.toFixed(0)}%</span>
      </div>
    </div>
  );
}

export default function CapitalRatios() {
  const totalBuffer = BUFFERS.conservation + BUFFERS.countercyclical + BUFFERS.gsib_surcharge;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Capital Adequacy Ratios</h2>
      <p className="text-gray-500 mb-6">Basel III/IV regulatory capital analysis with buffer requirements</p>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Ratio Bars */}
        <div className="lg:col-span-2 bg-white rounded-lg shadow p-6">
          <RatioBar label="CET1 Capital Ratio" ratio={RATIOS.cet1_ratio} minimum={MINIMUMS.cet1} buffer={totalBuffer} />
          <RatioBar label="Tier 1 Capital Ratio" ratio={RATIOS.tier1_ratio} minimum={MINIMUMS.tier1} buffer={totalBuffer} />
          <RatioBar label="Total Capital Ratio" ratio={RATIOS.total_capital_ratio} minimum={MINIMUMS.total_capital} buffer={totalBuffer} />
          <RatioBar label="Leverage Ratio" ratio={RATIOS.leverage_ratio} minimum={MINIMUMS.leverage} buffer={0.02} />
        </div>

        {/* Buffer Requirements */}
        <div className="space-y-4">
          <div className="bg-white rounded-lg shadow p-4">
            <h3 className="font-semibold mb-3">Capital Buffers</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Conservation Buffer</span>
                <span className="font-medium">{(BUFFERS.conservation * 100).toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Countercyclical Buffer</span>
                <span className="font-medium">{(BUFFERS.countercyclical * 100).toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">G-SIB Surcharge</span>
                <span className="font-medium">{(BUFFERS.gsib_surcharge * 100).toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Stress Capital Buffer</span>
                <span className="font-medium">{(BUFFERS.stress_capital * 100).toFixed(1)}%</span>
              </div>
              <div className="flex justify-between border-t pt-2 font-semibold">
                <span>Total Buffer</span>
                <span>{(totalBuffer * 100).toFixed(1)}%</span>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-4">
            <h3 className="font-semibold mb-3">Compliance Status</h3>
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-green-500" />
                <span className="text-sm">Meets Minimum Requirements</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-green-500" />
                <span className="text-sm">Meets Buffer Requirements</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* RWA Breakdown */}
      <div className="bg-white rounded-lg shadow p-6 mt-6">
        <h3 className="font-semibold mb-4">Risk-Weighted Assets Breakdown</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-gray-500 border-b">
              <th className="pb-2">Asset Category</th>
              <th className="pb-2 text-right">Exposure ($M)</th>
              <th className="pb-2 text-right">Risk Weight</th>
              <th className="pb-2 text-right">RWA ($M)</th>
            </tr>
          </thead>
          <tbody>
            {RWA_BREAKDOWN.map((row) => (
              <tr key={row.category} className="border-b border-gray-50">
                <td className="py-2">{row.category}</td>
                <td className="py-2 text-right">{row.exposure.toLocaleString()}</td>
                <td className="py-2 text-right">{row.rw}</td>
                <td className="py-2 text-right font-medium">{row.rwa.toLocaleString()}</td>
              </tr>
            ))}
            <tr className="font-semibold">
              <td className="py-2">Total</td>
              <td className="py-2 text-right">{RWA_BREAKDOWN.reduce((s, r) => s + r.exposure, 0).toLocaleString()}</td>
              <td />
              <td className="py-2 text-right">{RWA_BREAKDOWN.reduce((s, r) => s + r.rwa, 0).toLocaleString()}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
