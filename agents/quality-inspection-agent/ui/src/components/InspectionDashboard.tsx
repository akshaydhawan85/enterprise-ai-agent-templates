import React, { useEffect, useState } from "react";
import { getInspectionStats, getCAPAStats } from "../api";

interface Stats { total: number; passed: number; failed: number; pending: number; pass_rate: number; }
interface CAPAStats { total: number; open: number; closed: number; overdue: number; }

export default function InspectionDashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [capaStats, setCAPAStats] = useState<CAPAStats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getInspectionStats().then(setStats).catch((e) => setError(e.message));
    getCAPAStats().then(setCAPAStats).catch(() => {});
  }, []);

  const cards = stats ? [
    { label: "Total Inspections", value: stats.total, color: "bg-blue-500" },
    { label: "Pass Rate", value: `${stats.pass_rate}%`, color: "bg-green-500" },
    { label: "Failed", value: stats.failed, color: "bg-red-500" },
    { label: "Pending", value: stats.pending, color: "bg-yellow-500" },
  ] : [];

  const capaCards = capaStats ? [
    { label: "Open CAPAs", value: capaStats.open, color: "bg-orange-500" },
    { label: "Overdue CAPAs", value: capaStats.overdue, color: "bg-red-600" },
    { label: "Closed CAPAs", value: capaStats.closed, color: "bg-green-600" },
  ] : [];

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Inspection Dashboard</h2>
      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {cards.map((c) => (
          <div key={c.label} className="bg-white rounded-lg shadow p-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">{c.label}</p>
                <p className="text-3xl font-bold text-gray-900 mt-1">{c.value}</p>
              </div>
              <div className={`w-12 h-12 ${c.color} rounded-full opacity-20`} />
            </div>
          </div>
        ))}
      </div>

      {capaCards.length > 0 && (
        <>
          <h3 className="text-lg font-semibold text-gray-700 mb-3">CAPA Status</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
            {capaCards.map((c) => (
              <div key={c.label} className="bg-white rounded-lg shadow p-5">
                <p className="text-sm text-gray-500">{c.label}</p>
                <p className="text-2xl font-bold text-gray-900 mt-1">{c.value}</p>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-700 mb-4">Quick Actions</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: "New Inspection", href: "/inspections" },
            { label: "Log Defect", href: "/defects" },
            { label: "SPC Analysis", href: "/spc" },
            { label: "Create CAPA", href: "/capa" },
            { label: "Capability Study", href: "/capability" },
            { label: "Sampling Plan", href: "/sampling" },
            { label: "Supplier Scores", href: "/suppliers" },
            { label: "Pareto Analysis", href: "/pareto" },
          ].map((a) => (
            <a key={a.label} href={a.href}
              className="block p-3 border rounded-lg text-center text-sm font-medium text-quality-700 hover:bg-quality-50 transition">
              {a.label}
            </a>
          ))}
        </div>
      </div>
    </div>
  );
}
