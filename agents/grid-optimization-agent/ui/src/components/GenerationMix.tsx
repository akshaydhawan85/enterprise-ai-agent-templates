import React from "react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";

const FUEL_COLORS: Record<string, string> = {
  nuclear: "#8b5cf6",
  coal: "#6b7280",
  gas_cc: "#f97316",
  gas_ct: "#ef4444",
  solar: "#eab308",
  wind: "#22d3ee",
  hydro: "#3b82f6",
};

// Generate 24-hour generation mix data
const GENERATION_DATA = Array.from({ length: 24 }, (_, h) => {
  const solarProfile = [0, 0, 0, 0, 0, 0, 50, 200, 450, 700, 880, 960,
    1000, 980, 920, 820, 650, 420, 180, 30, 0, 0, 0, 0];
  const windProfile = [800, 850, 900, 950, 900, 850, 700, 600, 500, 450, 400, 380,
    350, 380, 420, 500, 600, 700, 800, 850, 900, 920, 880, 850];
  return {
    hour: h,
    nuclear: 1900,
    coal: 900,
    gas_cc: Math.max(0, 1200 - solarProfile[h] * 0.3),
    gas_ct: h >= 17 && h <= 20 ? 400 : 0,
    solar: solarProfile[h],
    wind: windProfile[h],
    hydro: 400,
  };
});

export default function GenerationMix() {
  const latestHour = GENERATION_DATA[12];
  const totalGen = Object.entries(latestHour)
    .filter(([k]) => k !== "hour")
    .reduce((sum, [, v]) => sum + (v as number), 0);

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Generation Mix</h2>

      <div className="grid grid-cols-7 gap-3 mb-6">
        {Object.entries(FUEL_COLORS).map(([fuel, color]) => {
          const val = latestHour[fuel as keyof typeof latestHour] as number;
          const pct = ((val / totalGen) * 100).toFixed(1);
          return (
            <div key={fuel} className="bg-gray-900 border border-gray-800 rounded-lg p-3 text-center">
              <div className="w-3 h-3 rounded-full mx-auto mb-1" style={{ backgroundColor: color }} />
              <p className="text-xs text-gray-500 capitalize">{fuel.replace("_", " ")}</p>
              <p className="text-lg font-bold">{val}</p>
              <p className="text-xs text-gray-500">{pct}%</p>
            </div>
          );
        })}
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">24-Hour Generation Stack (Stacked Area)</h3>
        <ResponsiveContainer width="100%" height={400}>
          <AreaChart data={GENERATION_DATA}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="hour" stroke="#9CA3AF" tickFormatter={(h) => `${h}:00`} />
            <YAxis stroke="#9CA3AF" tickFormatter={(v) => `${(v / 1000).toFixed(1)}k`} />
            <Tooltip contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }} />
            <Legend />
            <Area type="monotone" dataKey="nuclear" stackId="1" fill="#8b5cf6" stroke="#8b5cf6" />
            <Area type="monotone" dataKey="coal" stackId="1" fill="#6b7280" stroke="#6b7280" />
            <Area type="monotone" dataKey="gas_cc" stackId="1" fill="#f97316" stroke="#f97316" />
            <Area type="monotone" dataKey="gas_ct" stackId="1" fill="#ef4444" stroke="#ef4444" />
            <Area type="monotone" dataKey="hydro" stackId="1" fill="#3b82f6" stroke="#3b82f6" />
            <Area type="monotone" dataKey="wind" stackId="1" fill="#22d3ee" stroke="#22d3ee" />
            <Area type="monotone" dataKey="solar" stackId="1" fill="#eab308" stroke="#eab308" />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
