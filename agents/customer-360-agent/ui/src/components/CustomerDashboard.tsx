import React, { useEffect, useState } from "react";
import { getCustomers, getCLVSummary, getChurnSummary } from "../api";
import type { Customer, PaginatedResponse, CLVSummary, ChurnSummary } from "../types";

interface Props {
  onSelectCustomer: (id: string) => void;
}

export default function CustomerDashboard({ onSelectCustomer }: Props) {
  const [customers, setCustomers] = useState<PaginatedResponse<Customer> | null>(null);
  const [clvSummary, setCLVSummary] = useState<CLVSummary | null>(null);
  const [churnSummary, setChurnSummary] = useState<ChurnSummary | null>(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, [page, search]);

  async function loadData() {
    setLoading(true);
    try {
      const [custData, clv, churn] = await Promise.all([
        getCustomers(page, 15, search || undefined),
        getCLVSummary().catch(() => null),
        getChurnSummary().catch(() => null),
      ]);
      setCustomers(custData);
      if (clv) setCLVSummary(clv);
      if (churn) setChurnSummary(churn);
    } catch (err) {
      console.error("Dashboard load error:", err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Customer Dashboard</h2>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Total Customers</p>
          <p className="text-3xl font-bold text-gray-800">{customers?.total?.toLocaleString() ?? "--"}</p>
        </div>
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Portfolio CLV</p>
          <p className="text-3xl font-bold text-green-600">
            ${clvSummary?.total_portfolio_clv?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? "--"}
          </p>
          <p className="text-xs text-gray-400 mt-1">
            Avg: ${clvSummary?.avg_clv?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? "--"}
          </p>
        </div>
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">At-Risk Customers</p>
          <p className="text-3xl font-bold text-red-600">{churnSummary?.total_at_risk ?? "--"}</p>
          <p className="text-xs text-gray-400 mt-1">
            High: {churnSummary?.risk_distribution?.high ?? 0} | Med: {churnSummary?.risk_distribution?.medium ?? 0}
          </p>
        </div>
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Avg Churn Score</p>
          <p className="text-3xl font-bold text-orange-600">
            {churnSummary?.avg_churn_score?.toFixed(1) ?? "--"}
          </p>
          <p className="text-xs text-gray-400 mt-1">Score 0-100 (100 = highest risk)</p>
        </div>
      </div>

      {/* Customer table */}
      <div className="bg-white rounded-xl shadow">
        <div className="p-4 border-b flex items-center justify-between">
          <h3 className="font-semibold text-gray-700">Customers</h3>
          <input
            type="text"
            placeholder="Search by name or email..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="border rounded-lg px-3 py-2 text-sm w-72 focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
        </div>
        {loading ? (
          <div className="p-8 text-center text-gray-400">Loading...</div>
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-gray-600 uppercase text-xs">
                <tr>
                  <th className="px-4 py-3 text-left">Name</th>
                  <th className="px-4 py-3 text-left">Email</th>
                  <th className="px-4 py-3 text-left">Location</th>
                  <th className="px-4 py-3 text-left">Channel</th>
                  <th className="px-4 py-3 text-center">Status</th>
                  <th className="px-4 py-3 text-left">Joined</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {customers?.items.map((c) => (
                  <tr
                    key={c.id}
                    className="hover:bg-blue-50 cursor-pointer transition"
                    onClick={() => onSelectCustomer(c.id)}
                  >
                    <td className="px-4 py-3 font-medium text-blue-600">
                      {c.first_name} {c.last_name}
                    </td>
                    <td className="px-4 py-3 text-gray-600">{c.email}</td>
                    <td className="px-4 py-3 text-gray-600">
                      {c.city && c.state ? `${c.city}, ${c.state}` : c.country || "--"}
                    </td>
                    <td className="px-4 py-3 text-gray-600">{c.acquisition_channel || "--"}</td>
                    <td className="px-4 py-3 text-center">
                      <span
                        className={`px-2 py-1 rounded-full text-xs font-medium ${
                          c.is_active ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"
                        }`}
                      >
                        {c.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-500">
                      {c.acquisition_date ? new Date(c.acquisition_date).toLocaleDateString() : "--"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {customers && customers.total_pages > 1 && (
              <div className="p-4 border-t flex items-center justify-between text-sm">
                <span className="text-gray-500">
                  Page {page} of {customers.total_pages} ({customers.total} total)
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={() => setPage(Math.max(1, page - 1))}
                    disabled={page === 1}
                    className="px-3 py-1 border rounded hover:bg-gray-50 disabled:opacity-50"
                  >
                    Previous
                  </button>
                  <button
                    onClick={() => setPage(Math.min(customers.total_pages, page + 1))}
                    disabled={page === customers.total_pages}
                    className="px-3 py-1 border rounded hover:bg-gray-50 disabled:opacity-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
