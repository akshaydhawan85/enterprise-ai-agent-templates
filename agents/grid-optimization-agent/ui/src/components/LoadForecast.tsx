import React, { useState } from "react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

interface ForecastPoint {
  hour: number;
  load: number;
  lower: number;
  upper: number;
}

// Sample 24-hour load forecast data
const SAMPLE_FORECAST: ForecastPoint[] = Array.from({ length: 24 }, (_, h) => {
  const shapes = [0.62, 0.58, 0.56, 0.55, 0.56, 0.60, 0.68, 0.78, 0.88, 0.93, 0.95, 0.96,
    0.97, 0.98, 0.97, 0.96, 0.94, 0.95, 0.98, 1.0, 0.96, 0.90, 0.80, 0.70];
  const base = 8500;
  const load = Math.round(base * shapes[h]);
  return {
    hour: h,
    load,
    lower: Math.round(load * 0.95),
    upper: Math.round(load * 1.05),
  };
});

export default function LoadForecast() {
  const [temperature, setTemperature] = useState(85);
  const [data] = useState(SAMPLE_FORECAST);

  const peakLoad = Math.max(...data.map((d) => d.load));
  const minLoad = Math.min(...data.map((d) => d.load));
  const peakHour = data.find((d) => d.load === peakLoad)?.hour ?? 0;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Load Forecast</h2>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Peak Load</p>
          <p className="text-2xl font-bold mt-1">{peakLoad.toLocaleString()} <span className="text-sm text-gray-500">MW</span></p>
          <p className="text-xs text-gray-500 mt-1">at {peakHour}:00</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Minimum Load</p>
          <p className="text-2xl font-bold mt-1">{minLoad.toLocaleString()} <span className="text-sm text-gray-500">MW</span></p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Temperature</p>
          <p className="text-2xl font-bold mt-1">{temperature} <span className="text-sm text-gray-500">F</span></p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Load Factor</p>
          <p className="text-2xl font-bold mt-1">{((minLoad / peakLoad) * 100).toFixed(1)} <span className="text-sm text-gray-500">%</span></p>
        </div>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Day-Ahead Hourly Forecast with Confidence Interval</h3>
        <ResponsiveContainer width="100%" height={400}>
          <AreaChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="hour" stroke="#9CA3AF" tickFormatter={(h) => `${h}:00`} />
            <YAxis stroke="#9CA3AF" tickFormatter={(v) => `${(v / 1000).toFixed(1)}k`} />
            <Tooltip
              contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }}
              formatter={(val: number) => [`${val.toLocaleString()} MW`]}
            />
            <Area type="monotone" dataKey="upper" stroke="none" fill="#22c55e" fillOpacity={0.1} />
            <Area type="monotone" dataKey="load" stroke="#22c55e" fill="#22c55e" fillOpacity={0.3} strokeWidth={2} />
            <Area type="monotone" dataKey="lower" stroke="none" fill="#1F2937" fillOpacity={1} />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 flex items-center gap-4">
        <label className="text-sm text-gray-400">Temperature:</label>
        <input
          type="range" min={20} max={110} value={temperature}
          onChange={(e) => setTemperature(Number(e.target.value))}
          className="flex-1"
        />
        <span className="text-sm w-12">{temperature}F</span>
      </div>
    </div>
  );
}
