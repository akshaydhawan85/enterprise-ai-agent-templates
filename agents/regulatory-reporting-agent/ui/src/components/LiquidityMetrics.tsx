import React from "react";

const LCR_DATA = {
  hqla_level1: 12000,
  hqla_level2a: 2550,
  hqla_level2b: 750,
  total_hqla: 15300,
  total_outflows: 14000,
  total_inflows: 2800,
  net_cash_outflows: 11200,
  lcr_ratio: 1.366,
  meets_minimum: true,
};

const NSFR_DATA = {
  available_stable_funding: 42000,
  required_stable_funding: 35000,
  nsfr_ratio: 1.2,
  meets_minimum: true,
  asf_components: { capital: 8000, stable_retail: 19000, less_stable_retail: 9000, wholesale_gt1yr: 4000, wholesale_lt1yr: 2000 },
  rsf_components: { cash: 0, gov_bonds: 250, equities: 2500, mortgages: 9750, corporate_loans: 17000, other: 3000, off_bs: 2500 },
};

function GaugeChart({ value, label, min }: { value: number; label: string; min: number }) {
  const pct = Math.min(value * 100, 200);
  const angle = (pct / 200) * 180 - 90;
  const color = value >= min / 100 ? "#059669" : "#DC2626";

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-40 h-20 overflow-hidden">
        <svg viewBox="0 0 200 100" className="w-full">
          <path d="M 10 95 A 85 85 0 0 1 190 95" fill="none" stroke="#e5e7eb" strokeWidth="12" strokeLinecap="round" />
          <path
            d="M 10 95 A 85 85 0 0 1 190 95"
            fill="none"
            stroke={color}
            strokeWidth="12"
            strokeLinecap="round"
            strokeDasharray={`${(pct / 200) * 267} 267`}
          />
          <text x="100" y="85" textAnchor="middle" className="text-2xl font-bold" fill={color} fontSize="28">
            {(value * 100).toFixed(0)}%
          </text>
        </svg>
      </div>
      <p className="mt-2 font-medium text-gray-700">{label}</p>
      <p className="text-xs text-gray-400">Minimum: {min}%</p>
    </div>
  );
}

export default function LiquidityMetrics() {
  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Liquidity Metrics</h2>
      <p className="text-gray-500 mb-6">LCR and NSFR analysis with HQLA composition</p>

      {/* Gauges */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-lg shadow p-6 flex flex-col items-center">
          <GaugeChart value={LCR_DATA.lcr_ratio} label="Liquidity Coverage Ratio" min={100} />
          <div className="mt-4 w-full grid grid-cols-2 gap-2 text-sm">
            <div className="text-gray-500">Total HQLA</div>
            <div className="text-right font-medium">${LCR_DATA.total_hqla.toLocaleString()}M</div>
            <div className="text-gray-500">Net Cash Outflows</div>
            <div className="text-right font-medium">${LCR_DATA.net_cash_outflows.toLocaleString()}M</div>
          </div>
        </div>
        <div className="bg-white rounded-lg shadow p-6 flex flex-col items-center">
          <GaugeChart value={NSFR_DATA.nsfr_ratio} label="Net Stable Funding Ratio" min={100} />
          <div className="mt-4 w-full grid grid-cols-2 gap-2 text-sm">
            <div className="text-gray-500">Available Stable Funding</div>
            <div className="text-right font-medium">${NSFR_DATA.available_stable_funding.toLocaleString()}M</div>
            <div className="text-gray-500">Required Stable Funding</div>
            <div className="text-right font-medium">${NSFR_DATA.required_stable_funding.toLocaleString()}M</div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* HQLA Composition */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold mb-4">HQLA Composition</h3>
          <div className="space-y-3">
            {[
              { label: "Level 1 (Cash, Gov Bonds)", value: LCR_DATA.hqla_level1, color: "bg-blue-500", haircut: "0%" },
              { label: "Level 2A (GSE, AA Corp)", value: LCR_DATA.hqla_level2a, color: "bg-blue-300", haircut: "15%" },
              { label: "Level 2B (BBB Corp, Equities)", value: LCR_DATA.hqla_level2b, color: "bg-blue-200", haircut: "25-50%" },
            ].map((item) => (
              <div key={item.label}>
                <div className="flex justify-between text-sm mb-1">
                  <span>{item.label}</span>
                  <span className="font-medium">${item.value.toLocaleString()}M ({item.haircut} haircut)</span>
                </div>
                <div className="h-3 bg-gray-100 rounded-full overflow-hidden">
                  <div className={`h-full ${item.color} rounded-full`} style={{ width: `${(item.value / LCR_DATA.total_hqla) * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 pt-3 border-t flex justify-between font-semibold text-sm">
            <span>Total HQLA</span>
            <span>${LCR_DATA.total_hqla.toLocaleString()}M</span>
          </div>
        </div>

        {/* Cash Flows */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold mb-4">30-Day Stressed Cash Flows</h3>
          <div className="space-y-3 text-sm">
            <div>
              <p className="font-medium text-red-600 mb-2">Cash Outflows</p>
              {[
                { label: "Retail Stable (3%)", value: 300 },
                { label: "Retail Less Stable (10%)", value: 1000 },
                { label: "Wholesale Operational (25%)", value: 2500 },
                { label: "Wholesale Non-Op (100%)", value: 8000 },
                { label: "Committed Facilities", value: 2200 },
              ].map((item) => (
                <div key={item.label} className="flex justify-between py-1">
                  <span className="text-gray-600">{item.label}</span>
                  <span className="text-red-600">${item.value.toLocaleString()}M</span>
                </div>
              ))}
              <div className="flex justify-between pt-1 border-t font-medium">
                <span>Total Outflows</span>
                <span className="text-red-600">${LCR_DATA.total_outflows.toLocaleString()}M</span>
              </div>
            </div>
            <div>
              <p className="font-medium text-green-600 mb-2">Cash Inflows (capped at 75%)</p>
              <div className="flex justify-between py-1">
                <span className="text-gray-600">Total Inflows</span>
                <span className="text-green-600">${LCR_DATA.total_inflows.toLocaleString()}M</span>
              </div>
            </div>
            <div className="flex justify-between pt-2 border-t font-semibold">
              <span>Net Cash Outflows</span>
              <span>${LCR_DATA.net_cash_outflows.toLocaleString()}M</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
