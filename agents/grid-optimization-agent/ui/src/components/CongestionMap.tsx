import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import clsx from "clsx";

interface LineData {
  name: string;
  from: string;
  to: string;
  flow: number;
  capacity: number;
  utilization: number;
  shadowPrice: number;
}

const LINES: LineData[] = [
  { name: "North-South 345kV", from: "North", to: "South", flow: 1350, capacity: 1500, utilization: 90, shadowPrice: 12.5 },
  { name: "East-West 230kV", from: "East", to: "West", flow: 400, capacity: 800, utilization: 50, shadowPrice: 0 },
  { name: "North-East 345kV", from: "North", to: "East", flow: 1100, capacity: 1200, utilization: 91.7, shadowPrice: 15.2 },
  { name: "South-West 138kV", from: "South", to: "West", flow: 480, capacity: 500, utilization: 96, shadowPrice: 45.8 },
  { name: "North-West 345kV", from: "North", to: "West", flow: 600, capacity: 1000, utilization: 60, shadowPrice: 0 },
];

const LMP_DATA = [
  { zone: "North", lmp: 32.50, energy: 30, congestion: -0.5, losses: 3.0 },
  { zone: "South", lmp: 48.20, energy: 30, congestion: 15.2, losses: 3.0 },
  { zone: "East", lmp: 38.80, energy: 30, congestion: 5.8, losses: 3.0 },
  { zone: "West", lmp: 55.40, energy: 30, congestion: 22.1, losses: 3.3 },
];

function getUtilColor(pct: number) {
  if (pct >= 95) return "#ef4444";
  if (pct >= 90) return "#f97316";
  if (pct >= 80) return "#eab308";
  return "#22c55e";
}

export default function CongestionMap() {
  const congested = LINES.filter((l) => l.utilization >= 90);

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Transmission Congestion</h2>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Congested Lines</p>
          <p className="text-2xl font-bold text-orange-400">{congested.length} / {LINES.length}</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Max Utilization</p>
          <p className="text-2xl font-bold text-red-400">{Math.max(...LINES.map((l) => l.utilization)).toFixed(1)}%</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">LMP Spread</p>
          <p className="text-2xl font-bold">${(Math.max(...LMP_DATA.map((d) => d.lmp)) - Math.min(...LMP_DATA.map((d) => d.lmp))).toFixed(2)}/MWh</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Line Utilization</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={LINES} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis type="number" domain={[0, 100]} stroke="#9CA3AF" tickFormatter={(v) => `${v}%`} />
              <YAxis type="category" dataKey="name" stroke="#9CA3AF" width={150} tick={{ fontSize: 12 }} />
              <Tooltip contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }} formatter={(v: number) => `${v}%`} />
              <Bar dataKey="utilization" radius={[0, 4, 4, 0]}>
                {LINES.map((entry, i) => (
                  <Cell key={i} fill={getUtilColor(entry.utilization)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Locational Marginal Prices</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={LMP_DATA}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="zone" stroke="#9CA3AF" />
              <YAxis stroke="#9CA3AF" tickFormatter={(v) => `$${v}`} />
              <Tooltip contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }} formatter={(v: number) => `$${v.toFixed(2)}/MWh`} />
              <Bar dataKey="energy" stackId="a" fill="#22c55e" name="Energy" />
              <Bar dataKey="congestion" stackId="a" fill="#f97316" name="Congestion" />
              <Bar dataKey="losses" stackId="a" fill="#6b7280" name="Losses" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
        <h3 className="text-lg font-semibold p-4 border-b border-gray-800">Transmission Lines Detail</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-left text-gray-500">
              <th className="px-4 py-3">Line</th>
              <th className="px-4 py-3">From</th>
              <th className="px-4 py-3">To</th>
              <th className="px-4 py-3 text-right">Flow</th>
              <th className="px-4 py-3 text-right">Capacity</th>
              <th className="px-4 py-3">Utilization</th>
              <th className="px-4 py-3 text-right">Shadow Price</th>
            </tr>
          </thead>
          <tbody>
            {LINES.map((l) => (
              <tr key={l.name} className={clsx("border-b border-gray-800/50", l.utilization >= 90 && "bg-red-900/10")}>
                <td className="px-4 py-3 font-medium">{l.name}</td>
                <td className="px-4 py-3 text-gray-400">{l.from}</td>
                <td className="px-4 py-3 text-gray-400">{l.to}</td>
                <td className="px-4 py-3 text-right">{l.flow} MW</td>
                <td className="px-4 py-3 text-right">{l.capacity} MW</td>
                <td className="px-4 py-3">
                  <span style={{ color: getUtilColor(l.utilization) }} className="font-mono font-bold">
                    {l.utilization.toFixed(1)}%
                  </span>
                </td>
                <td className="px-4 py-3 text-right font-mono">{l.shadowPrice > 0 ? `$${l.shadowPrice.toFixed(2)}` : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
