import React, { useEffect, useState } from "react";
import { api } from "../api/client";

interface ConcentrationRow {
  name: string;
  exposure_amount: number;
  exposure_pct: number;
  limit_pct: number;
  within_limit: boolean;
}

export default function PortfolioView() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const result = await api.getConcentration();
      setData(result);
    } catch {
      // handle error
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <p className="text-gray-500">Loading portfolio data...</p>;
  if (!data) return <p className="text-gray-500">No portfolio data available.</p>;

  const renderTable = (title: string, rows: ConcentrationRow[]) => (
    <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
      <h3 className="text-lg font-semibold p-4 border-b border-gray-700">{title}</h3>
      {rows.length === 0 ? (
        <p className="p-4 text-gray-500 text-sm">No data available.</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-700">
              <th className="text-left py-2 px-4 text-gray-400">Name</th>
              <th className="text-right py-2 px-4 text-gray-400">Exposure</th>
              <th className="text-right py-2 px-4 text-gray-400">% of Portfolio</th>
              <th className="text-right py-2 px-4 text-gray-400">Limit</th>
              <th className="text-center py-2 px-4 text-gray-400">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-b border-gray-800">
                <td className="py-2 px-4 text-gray-300">{row.name}</td>
                <td className="text-right py-2 px-4">${(row.exposure_amount / 1_000_000).toFixed(2)}M</td>
                <td className="text-right py-2 px-4">{row.exposure_pct.toFixed(1)}%</td>
                <td className="text-right py-2 px-4 text-gray-500">{row.limit_pct.toFixed(1)}%</td>
                <td className="text-center py-2 px-4">
                  <span className={`text-xs font-medium ${row.within_limit ? "text-emerald-400" : "text-red-400"}`}>
                    {row.within_limit ? "OK" : "BREACH"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Portfolio Concentration</h2>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
          <p className="text-sm text-gray-400">Total Portfolio Exposure</p>
          <p className="text-3xl font-bold text-credit-400 mt-1">
            ${((data.total_portfolio_exposure as number || 0) / 1_000_000).toFixed(1)}M
          </p>
        </div>
        <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
          <p className="text-sm text-gray-400">Concentration Breaches</p>
          <p className={`text-3xl font-bold mt-1 ${(data.breaches as number) > 0 ? "text-red-400" : "text-emerald-400"}`}>
            {data.breaches as number || 0}
          </p>
        </div>
      </div>

      <div className="space-y-6">
        {renderTable("Industry Concentration", (data.industry_concentrations || []) as ConcentrationRow[])}
        {renderTable("Geography Concentration", (data.geography_concentrations || []) as ConcentrationRow[])}
        {renderTable("Borrower Concentration", (data.borrower_concentrations || []) as ConcentrationRow[])}
      </div>

      {data.overall_assessment && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mt-6">
          <p className="text-sm text-gray-400">{String(data.overall_assessment)}</p>
        </div>
      )}
    </div>
  );
}
