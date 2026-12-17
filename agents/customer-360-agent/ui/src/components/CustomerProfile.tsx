import React, { useEffect, useState } from "react";
import { getCustomerProfile } from "../api";
import type { CustomerProfile as ProfileType } from "../types";

interface Props {
  customerId: string;
  onBack: () => void;
}

export default function CustomerProfile({ customerId, onBack }: Props) {
  const [profile, setProfile] = useState<ProfileType | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadProfile();
  }, [customerId]);

  async function loadProfile() {
    setLoading(true);
    setError("");
    try {
      const data = await getCustomerProfile(customerId);
      setProfile(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  if (loading) return <div className="text-center py-12 text-gray-400">Loading profile...</div>;
  if (error) return <div className="text-center py-12 text-red-500">{error}</div>;
  if (!profile) return null;

  const { customer, transaction_summary: tx, rfm_scores, segments, predictions, recent_interactions } = profile;
  const clv = predictions.clv;
  const churn = predictions.churn;

  return (
    <div>
      <button onClick={onBack} className="text-blue-600 hover:text-blue-800 text-sm mb-4 flex items-center gap-1">
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
        </svg>
        Back to Dashboard
      </button>

      {/* Header */}
      <div className="bg-white rounded-xl shadow p-6 mb-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-2xl font-bold text-gray-800">{customer.name}</h2>
            <p className="text-gray-500">{customer.email}</p>
            <div className="flex gap-4 mt-2 text-sm text-gray-600">
              {customer.phone && <span>Phone: {customer.phone}</span>}
              {customer.location && <span>Location: {customer.location}</span>}
              {customer.acquisition_channel && <span>Channel: {customer.acquisition_channel}</span>}
            </div>
          </div>
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${customer.is_active ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"}`}>
            {customer.is_active ? "Active" : "Inactive"}
          </span>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Total Spend</p>
          <p className="text-xl font-bold text-gray-800">${tx.total_spend.toLocaleString()}</p>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Transactions</p>
          <p className="text-xl font-bold text-gray-800">{tx.total_transactions}</p>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Avg Order</p>
          <p className="text-xl font-bold text-gray-800">${tx.avg_order_value.toFixed(2)}</p>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <p className="text-xs text-gray-500 uppercase">CLV</p>
          <p className="text-xl font-bold text-green-600">{clv ? `$${clv.score.toLocaleString()}` : "--"}</p>
          {clv && <p className="text-xs text-gray-400">Confidence: {(clv.confidence * 100).toFixed(0)}%</p>}
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Churn Risk</p>
          <p className={`text-xl font-bold ${churn ? (churn.score >= 70 ? "text-red-600" : churn.score >= 40 ? "text-orange-500" : "text-green-600") : "text-gray-400"}`}>
            {churn ? `${churn.score}%` : "--"}
          </p>
          {churn && <p className="text-xs text-gray-400">{churn.score >= 70 ? "High" : churn.score >= 40 ? "Medium" : "Low"} Risk</p>}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* RFM Scores */}
        {rfm_scores && (
          <div className="bg-white rounded-xl shadow p-5">
            <h3 className="font-semibold text-gray-700 mb-3">RFM Scores</h3>
            <div className="space-y-3">
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">Recency</span>
                  <span className="font-medium">{rfm_scores.recency_days ?? "--"} days ago</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div className="bg-blue-500 h-2 rounded-full" style={{ width: `${Math.max(0, 100 - (rfm_scores.recency_days ?? 0) / 3)}%` }} />
                </div>
              </div>
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">Frequency</span>
                  <span className="font-medium">{rfm_scores.frequency} purchases</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div className="bg-green-500 h-2 rounded-full" style={{ width: `${Math.min(100, rfm_scores.frequency * 5)}%` }} />
                </div>
              </div>
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">Monetary</span>
                  <span className="font-medium">${rfm_scores.monetary.toLocaleString()}</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div className="bg-purple-500 h-2 rounded-full" style={{ width: `${Math.min(100, rfm_scores.monetary / 50)}%` }} />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Segments */}
        <div className="bg-white rounded-xl shadow p-5">
          <h3 className="font-semibold text-gray-700 mb-3">Segment Memberships</h3>
          {segments.length === 0 ? (
            <p className="text-gray-400 text-sm">No segments assigned</p>
          ) : (
            <div className="space-y-2">
              {segments.map((s, i) => (
                <div key={i} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2">
                  <div>
                    <span className="font-medium text-gray-800 text-sm">{s.name}</span>
                    <span className="text-xs text-gray-400 ml-2">({s.type})</span>
                  </div>
                  {s.score != null && <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded">Score: {s.score}</span>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Top Categories */}
        <div className="bg-white rounded-xl shadow p-5">
          <h3 className="font-semibold text-gray-700 mb-3">Top Purchase Categories</h3>
          {tx.top_categories.length === 0 ? (
            <p className="text-gray-400 text-sm">No category data</p>
          ) : (
            <div className="space-y-2">
              {tx.top_categories.map((cat, i) => (
                <div key={i} className="flex items-center justify-between">
                  <span className="text-sm text-gray-700">{cat.category}</span>
                  <div className="text-right">
                    <span className="text-sm font-medium text-gray-800">${cat.spend.toLocaleString()}</span>
                    <span className="text-xs text-gray-400 ml-2">({cat.purchases} purchases)</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Interactions */}
        <div className="bg-white rounded-xl shadow p-5">
          <h3 className="font-semibold text-gray-700 mb-3">Recent Interactions</h3>
          {recent_interactions.length === 0 ? (
            <p className="text-gray-400 text-sm">No recent interactions</p>
          ) : (
            <div className="space-y-2">
              {recent_interactions.map((ix, i) => (
                <div key={i} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2 text-sm">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-gray-700 capitalize">{ix.type.replace(/_/g, " ")}</span>
                    {ix.channel && <span className="text-xs text-gray-400">via {ix.channel}</span>}
                  </div>
                  <div className="flex items-center gap-3">
                    {ix.sentiment !== null && (
                      <span className={`text-xs px-2 py-0.5 rounded ${ix.sentiment > 0 ? "bg-green-100 text-green-700" : ix.sentiment < 0 ? "bg-red-100 text-red-700" : "bg-gray-100 text-gray-600"}`}>
                        {ix.sentiment > 0 ? "Positive" : ix.sentiment < 0 ? "Negative" : "Neutral"}
                      </span>
                    )}
                    {ix.occurred_at && <span className="text-xs text-gray-400">{new Date(ix.occurred_at).toLocaleDateString()}</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
