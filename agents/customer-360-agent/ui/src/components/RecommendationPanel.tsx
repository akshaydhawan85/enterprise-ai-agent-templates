import React, { useState } from "react";
import { getRecommendations, getCustomers } from "../api";
import type { Customer } from "../types";

export default function RecommendationPanel() {
  const [customerId, setCustomerId] = useState("");
  const [recommendations, setRecommendations] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searchResults, setSearchResults] = useState<Customer[]>([]);
  const [searchQuery, setSearchQuery] = useState("");

  async function handleSearch(query: string) {
    setSearchQuery(query);
    if (query.length < 2) {
      setSearchResults([]);
      return;
    }
    try {
      const data = await getCustomers(1, 5, query);
      setSearchResults(data.items);
    } catch {
      setSearchResults([]);
    }
  }

  async function loadRecommendations(id: string) {
    setLoading(true);
    setError("");
    try {
      const data = await getRecommendations(id);
      setRecommendations(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function selectCustomer(c: Customer) {
    setCustomerId(c.id);
    setSearchQuery(`${c.first_name} ${c.last_name} (${c.email})`);
    setSearchResults([]);
    loadRecommendations(c.id);
  }

  const actionColors: Record<string, string> = {
    retain: "border-red-500 bg-red-50",
    grow: "border-green-500 bg-green-50",
    engage: "border-blue-500 bg-blue-50",
    buy: "border-purple-500 bg-purple-50",
  };

  const actionLabels: Record<string, string> = {
    retain: "Retention",
    grow: "Growth",
    engage: "Engagement",
    buy: "Purchase",
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Next Best Action Recommendations</h2>

      {/* Customer search */}
      <div className="bg-white rounded-xl shadow p-5 mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">Select Customer</label>
        <div className="relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => handleSearch(e.target.value)}
            placeholder="Search by name or email..."
            className="w-full border rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
          {searchResults.length > 0 && (
            <div className="absolute z-10 w-full bg-white border rounded-lg shadow-lg mt-1 max-h-48 overflow-y-auto">
              {searchResults.map((c) => (
                <button
                  key={c.id}
                  onClick={() => selectCustomer(c)}
                  className="w-full text-left px-4 py-2 text-sm hover:bg-blue-50 border-b last:border-0"
                >
                  <span className="font-medium">{c.first_name} {c.last_name}</span>
                  <span className="text-gray-400 ml-2">{c.email}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {loading && <div className="text-center py-8 text-gray-400">Loading recommendations...</div>}
      {error && <div className="bg-red-50 text-red-700 p-4 rounded-lg mb-4">{error}</div>}

      {recommendations && (
        <div className="space-y-6">
          {/* Next Best Action */}
          {recommendations.next_best_action && (
            <div className={`rounded-xl shadow p-5 border-l-4 ${actionColors[recommendations.next_best_action.action] || "border-gray-300 bg-gray-50"}`}>
              <div className="flex items-start justify-between">
                <div>
                  <span className={`text-xs font-bold uppercase ${recommendations.next_best_action.action === "retain" ? "text-red-600" : "text-blue-600"}`}>
                    {actionLabels[recommendations.next_best_action.action] || "Action"} - Priority #{recommendations.next_best_action.priority || 1}
                  </span>
                  <h3 className="text-lg font-semibold text-gray-800 mt-1">
                    {recommendations.next_best_action.offer}
                  </h3>
                  <p className="text-sm text-gray-600 mt-1">{recommendations.next_best_action.reason}</p>
                </div>
                {recommendations.next_best_action.expected_impact && (
                  <div className="text-right">
                    <p className="text-xs text-gray-500">Expected Impact</p>
                    <p className="text-lg font-bold text-green-600">
                      ${recommendations.next_best_action.expected_impact.toLocaleString()}
                    </p>
                  </div>
                )}
              </div>
              {recommendations.next_best_action.channel && (
                <p className="text-xs text-gray-500 mt-2">
                  Recommended channel: <span className="font-medium">{recommendations.next_best_action.channel}</span>
                </p>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Product Recommendations */}
            {recommendations.product_recommendations && (
              <div className="bg-white rounded-xl shadow p-5">
                <h3 className="font-semibold text-gray-700 mb-3">Product Recommendations</h3>
                <div className="space-y-2">
                  {recommendations.product_recommendations.map((p: any, i: number) => (
                    <div key={i} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2">
                      <div>
                        <p className="text-sm font-medium text-gray-800">{p.category}</p>
                        <p className="text-xs text-gray-400">Method: {p.method}</p>
                      </div>
                      <div className="text-right">
                        <p className="text-sm font-medium text-gray-700">~${p.avg_price}</p>
                        <p className="text-xs text-gray-400">{(p.confidence * 100).toFixed(0)}% confidence</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Channel Preference */}
            {recommendations.channel_preference && (
              <div className="bg-white rounded-xl shadow p-5">
                <h3 className="font-semibold text-gray-700 mb-3">Channel Preference</h3>
                <p className="text-sm text-gray-600 mb-3">
                  Best channel: <span className="font-bold text-blue-600">{recommendations.channel_preference.preferred_channel}</span>
                </p>
                {recommendations.channel_preference.channels && Object.entries(recommendations.channel_preference.channels).map(([ch, stats]: [string, any]) => (
                  <div key={ch} className="mb-2">
                    <div className="flex justify-between text-sm">
                      <span className="capitalize text-gray-600">{ch}</span>
                      <span className="text-gray-500">Score: {(stats.score * 100).toFixed(0)}%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-1.5 mt-0.5">
                      <div className="bg-blue-500 h-1.5 rounded-full" style={{ width: `${stats.score * 100}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Best Contact Time */}
            {recommendations.best_contact_time && (
              <div className="bg-white rounded-xl shadow p-5">
                <h3 className="font-semibold text-gray-700 mb-3">Optimal Contact Time</h3>
                <div className="grid grid-cols-2 gap-4">
                  <div className="bg-blue-50 rounded-lg p-3 text-center">
                    <p className="text-xs text-gray-500">Best Day</p>
                    <p className="text-lg font-bold text-blue-700">{recommendations.best_contact_time.best_day}</p>
                  </div>
                  <div className="bg-blue-50 rounded-lg p-3 text-center">
                    <p className="text-xs text-gray-500">Best Hour</p>
                    <p className="text-lg font-bold text-blue-700">{recommendations.best_contact_time.best_hour}:00</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {!recommendations && !loading && (
        <div className="text-center py-16 text-gray-400">
          <p className="text-lg mb-2">Search for a customer above to see their personalized recommendations.</p>
          <p className="text-sm">The AI agent will determine the best action based on CLV, churn risk, and engagement history.</p>
        </div>
      )}
    </div>
  );
}
