import React, { useEffect, useState } from "react";
import { api } from "../api/client";

interface Stats {
  totalApplications: number;
  pendingReview: number;
  approved: number;
  declined: number;
  portfolioExposure: number;
  concentrationBreaches: number;
}

export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [recentAudit, setRecentAudit] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    loadDashboard();
  }, []);

  const loadDashboard = async () => {
    try {
      const [apps, concentration, audit] = await Promise.all([
        api.listApplications() as Promise<Record<string, unknown>>,
        api.getConcentration() as Promise<Record<string, unknown>>,
        api.recentAudit(10) as Promise<Record<string, unknown>>,
      ]);

      const items = (apps.items || []) as Record<string, unknown>[];
      setStats({
        totalApplications: (apps.total as number) || 0,
        pendingReview: items.filter((a) => a.status === "in_review" || a.status === "submitted").length,
        approved: items.filter((a) => a.status === "approved").length,
        declined: items.filter((a) => a.status === "declined").length,
        portfolioExposure: (concentration.total_portfolio_exposure as number) || 0,
        concentrationBreaches: (concentration.breaches as number) || 0,
      });

      setRecentAudit((audit.entries || []) as Record<string, unknown>[]);
    } catch {
      // Dashboard loads what it can
    }
  };

  const cards = [
    { label: "Total Applications", value: stats?.totalApplications ?? 0, color: "text-blue-400" },
    { label: "Pending Review", value: stats?.pendingReview ?? 0, color: "text-yellow-400" },
    { label: "Approved", value: stats?.approved ?? 0, color: "text-emerald-400" },
    { label: "Declined", value: stats?.declined ?? 0, color: "text-red-400" },
    { label: "Portfolio Exposure", value: `$${((stats?.portfolioExposure ?? 0) / 1_000_000).toFixed(1)}M`, color: "text-purple-400" },
    { label: "Concentration Breaches", value: stats?.concentrationBreaches ?? 0, color: stats?.concentrationBreaches ? "text-red-400" : "text-emerald-400" },
  ];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Underwriting Dashboard</h2>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        {cards.map((card) => (
          <div key={card.label} className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <p className="text-sm text-gray-400">{card.label}</p>
            <p className={`text-3xl font-bold mt-1 ${card.color}`}>{card.value}</p>
          </div>
        ))}
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h3 className="text-lg font-semibold mb-4">Recent Activity</h3>
        {recentAudit.length === 0 ? (
          <p className="text-gray-500 text-sm">No recent activity. Submit a loan application to get started.</p>
        ) : (
          <div className="space-y-2">
            {recentAudit.map((entry, idx) => (
              <div key={idx} className="flex justify-between items-center text-sm py-2 border-b border-gray-700 last:border-0">
                <div>
                  <span className="text-gray-300 font-medium">{String(entry.action).replace(/_/g, " ")}</span>
                  <span className="text-gray-500 ml-2">on {String(entry.entity_type)}</span>
                </div>
                <span className="text-gray-500 text-xs">{String(entry.actor)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
