import React from "react";

const CONSOLIDATION_OPPS = [
  { vendor: "Pacific Components", poCount: 8, current: 142000, savings: 11360, pct: 8.0 },
  { vendor: "Office Depot", poCount: 12, current: 89000, savings: 6230, pct: 7.0 },
  { vendor: "FastFreight Logistics", poCount: 6, current: 67000, savings: 4020, pct: 6.0 },
];

const BLANKET_RECS = [
  { vendor: "SteelCorp", category: "Direct Materials", annualSpend: 3200000, frequency: 24, savings: 256000 },
  { vendor: "ChemSupply Inc", category: "MRO", annualSpend: 450000, frequency: 18, savings: 36000 },
];

const PAYMENT_OPTS = [
  { vendor: "TechServe Pro", terms: "2/10 net 30", apr: 37.2, annualSpend: 2850000, savings: 57000, action: "TAKE" },
  { vendor: "Pacific Components", terms: "1/15 net 45", apr: 12.2, annualSpend: 1200000, savings: 12000, action: "TAKE" },
  { vendor: "BudgetSupply Co", terms: "0.5/5 net 60", apr: 3.3, annualSpend: 500000, savings: 2500, action: "SKIP" },
];

export default function OrderOptimizer() {
  const totalSavings = CONSOLIDATION_OPPS.reduce((s, o) => s + o.savings, 0)
    + BLANKET_RECS.reduce((s, o) => s + o.savings, 0)
    + PAYMENT_OPTS.filter((p) => p.action === "TAKE").reduce((s, p) => s + p.savings, 0);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Order Optimizer</h2>
          <p className="text-sm text-gray-500 mt-1">PO consolidation, blanket orders, and payment term optimization</p>
        </div>
        <div className="bg-green-50 border border-green-200 rounded-lg p-3 text-center">
          <p className="text-xs text-green-600">Total Estimated Savings</p>
          <p className="text-2xl font-bold text-green-700">${(totalSavings / 1000).toFixed(0)}K</p>
        </div>
      </div>

      {/* Consolidation */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b">
          <h3 className="font-semibold text-gray-700">PO Consolidation Opportunities</h3>
          <p className="text-xs text-gray-500 mt-0.5">Merge multiple small POs for volume discounts</p>
        </div>
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500">Vendor</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500">PO Count</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500">Current Total</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500">Est. Savings</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500">Savings %</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {CONSOLIDATION_OPPS.map((o) => (
              <tr key={o.vendor} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium">{o.vendor}</td>
                <td className="px-4 py-3 text-center text-sm">{o.poCount}</td>
                <td className="px-4 py-3 text-right text-sm">${o.current.toLocaleString()}</td>
                <td className="px-4 py-3 text-right text-sm font-medium text-green-600">${o.savings.toLocaleString()}</td>
                <td className="px-4 py-3 text-center text-sm">{o.pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Blanket orders */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b">
          <h3 className="font-semibold text-gray-700">Blanket Order Recommendations</h3>
          <p className="text-xs text-gray-500 mt-0.5">Framework agreements for recurring high-volume purchases</p>
        </div>
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500">Vendor</th>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500">Category</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500">Annual Spend</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500">Orders/Year</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500">Est. Savings</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {BLANKET_RECS.map((b) => (
              <tr key={b.vendor} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium">{b.vendor}</td>
                <td className="px-4 py-3 text-sm">{b.category}</td>
                <td className="px-4 py-3 text-right text-sm">${(b.annualSpend / 1e6).toFixed(1)}M</td>
                <td className="px-4 py-3 text-center text-sm">{b.frequency}</td>
                <td className="px-4 py-3 text-right text-sm font-medium text-green-600">${(b.savings / 1000).toFixed(0)}K</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Payment terms */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b">
          <h3 className="font-semibold text-gray-700">Early Payment Discount Analysis</h3>
          <p className="text-xs text-gray-500 mt-0.5">Cost of capital: 8.0% -- TAKE discount if APR exceeds cost of capital</p>
        </div>
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500">Vendor</th>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500">Terms</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500">APR</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500">Annual Savings</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {PAYMENT_OPTS.map((p) => (
              <tr key={p.vendor} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium">{p.vendor}</td>
                <td className="px-4 py-3 text-sm">{p.terms}</td>
                <td className="px-4 py-3 text-center text-sm font-medium">{p.apr}%</td>
                <td className="px-4 py-3 text-right text-sm">${p.savings.toLocaleString()}</td>
                <td className="px-4 py-3 text-center">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${p.action === "TAKE" ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-600"}`}>
                    {p.action}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
