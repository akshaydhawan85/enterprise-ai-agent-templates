import React, { useEffect, useState } from "react";
import { runInventoryAudit } from "../api";
import type { InventoryAuditResult } from "../types";

interface Props {
  storeId: string;
}

export function InventoryPanel({ storeId }: Props) {
  const [audit, setAudit] = useState<InventoryAuditResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [department, setDepartment] = useState("");

  const runAudit = async () => {
    setLoading(true);
    try {
      const result = await runInventoryAudit(storeId, { department: department || undefined });
      setAudit(result);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runAudit();
  }, [storeId]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Inventory Accuracy</h2>
        <div className="flex gap-3 items-center">
          <input
            type="text"
            placeholder="Filter by department"
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className="text-sm border border-gray-300 rounded-md px-3 py-1.5"
          />
          <button
            onClick={runAudit}
            disabled={loading}
            className="px-4 py-2 bg-primary-600 text-white rounded-md text-sm hover:bg-primary-700 disabled:opacity-50"
          >
            {loading ? "Analyzing..." : "Run Audit"}
          </button>
        </div>
      </div>

      {audit && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">On-Hand Accuracy</p>
              <p className={`text-2xl font-bold ${audit.on_hand_accuracy_pct >= 95 ? "text-green-600" : "text-red-600"}`}>
                {audit.on_hand_accuracy_pct}%
              </p>
              <p className="text-xs text-gray-400">Target: 95%</p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">SKUs Counted</p>
              <p className="text-2xl font-bold text-gray-900">{audit.total_skus_counted}</p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Variance (Units)</p>
              <p className="text-2xl font-bold text-amber-600">{audit.total_variance_units}</p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Variance (Value)</p>
              <p className="text-2xl font-bold text-red-600">${audit.total_variance_value.toLocaleString()}</p>
            </div>
          </div>

          {/* Department breakdown */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200">
            <div className="px-4 py-3 border-b border-gray-200">
              <h3 className="font-medium text-gray-900">Department Breakdown</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-gray-500">Department</th>
                    <th className="px-4 py-2 text-right text-gray-500">Counted</th>
                    <th className="px-4 py-2 text-right text-gray-500">Accuracy %</th>
                    <th className="px-4 py-2 text-right text-gray-500">Variance $</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(audit.department_breakdown).map(([dept, data]) => (
                    <tr key={dept} className="border-t border-gray-100 hover:bg-gray-50">
                      <td className="px-4 py-2 font-medium">{dept}</td>
                      <td className="px-4 py-2 text-right">{data.total_counted}</td>
                      <td className={`px-4 py-2 text-right ${data.accuracy_pct >= 95 ? "text-green-600" : "text-red-600"}`}>
                        {data.accuracy_pct}%
                      </td>
                      <td className="px-4 py-2 text-right text-red-600">${data.variance_value.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Discrepancies */}
          {audit.discrepancies.length > 0 && (
            <div className="bg-white rounded-lg shadow-sm border border-gray-200">
              <div className="px-4 py-3 border-b border-gray-200">
                <h3 className="font-medium text-gray-900">Top Discrepancies</h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-4 py-2 text-left text-gray-500">SKU</th>
                      <th className="px-4 py-2 text-left text-gray-500">Item</th>
                      <th className="px-4 py-2 text-left text-gray-500">Department</th>
                      <th className="px-4 py-2 text-right text-gray-500">Variance</th>
                      <th className="px-4 py-2 text-right text-gray-500">Var %</th>
                      <th className="px-4 py-2 text-right text-gray-500">Var $</th>
                    </tr>
                  </thead>
                  <tbody>
                    {audit.discrepancies.slice(0, 15).map((d, i) => (
                      <tr key={i} className="border-t border-gray-100 hover:bg-gray-50">
                        <td className="px-4 py-2 font-mono text-xs">{d.sku}</td>
                        <td className="px-4 py-2">{d.item_name}</td>
                        <td className="px-4 py-2">{d.department}</td>
                        <td className="px-4 py-2 text-right">{d.variance}</td>
                        <td className="px-4 py-2 text-right">{d.variance_pct}%</td>
                        <td className="px-4 py-2 text-right text-red-600">${Math.abs(d.variance_value).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Recommendations */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
            <h3 className="font-medium text-gray-900 mb-3">Recommendations</h3>
            <ul className="space-y-2">
              {audit.recommendations.map((rec, i) => (
                <li key={i} className="text-sm text-gray-700 pl-4 border-l-2 border-primary-400">
                  {rec}
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
