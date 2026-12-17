import React from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";

const SOLAR_DATA = Array.from({ length: 24 }, (_, h) => {
  const forecast = [0, 0, 0, 0, 0, 0, 50, 200, 450, 700, 880, 960, 1000, 980, 920, 820, 650, 420, 180, 30, 0, 0, 0, 0];
  const actual = forecast.map((v) => Math.round(v * (0.85 + Math.random() * 0.3)));
  return { hour: h, forecast: forecast[h], actual: actual[h] };
});

const WIND_DATA = Array.from({ length: 24 }, (_, h) => {
  const forecast = [800, 850, 900, 950, 900, 850, 700, 600, 500, 450, 400, 380, 350, 380, 420, 500, 600, 700, 800, 850, 900, 920, 880, 850];
  const actual = forecast.map((v) => Math.round(v * (0.8 + Math.random() * 0.4)));
  return { hour: h, forecast: forecast[h], actual: actual[h] };
});

export default function RenewableMonitor() {
  const currentSolar = SOLAR_DATA[12];
  const currentWind = WIND_DATA[12];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Renewable Monitor</h2>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-gray-900 border border-yellow-800/50 rounded-lg p-4">
          <p className="text-xs text-yellow-500">Solar Output</p>
          <p className="text-2xl font-bold text-yellow-400">{currentSolar.actual} MW</p>
          <p className="text-xs text-gray-500 mt-1">Forecast: {currentSolar.forecast} MW</p>
        </div>
        <div className="bg-gray-900 border border-cyan-800/50 rounded-lg p-4">
          <p className="text-xs text-cyan-500">Wind Output</p>
          <p className="text-2xl font-bold text-cyan-400">{currentWind.actual} MW</p>
          <p className="text-xs text-gray-500 mt-1">Forecast: {currentWind.forecast} MW</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Solar Capacity Factor</p>
          <p className="text-2xl font-bold">{((currentSolar.actual / 2000) * 100).toFixed(1)}%</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Wind Capacity Factor</p>
          <p className="text-2xl font-bold">{((currentWind.actual / 1500) * 100).toFixed(1)}%</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4 text-yellow-400">Solar: Actual vs Forecast</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={SOLAR_DATA}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="hour" stroke="#9CA3AF" tickFormatter={(h) => `${h}:00`} />
              <YAxis stroke="#9CA3AF" />
              <Tooltip contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }} />
              <Legend />
              <Line type="monotone" dataKey="forecast" stroke="#ca8a04" strokeDasharray="5 5" dot={false} />
              <Line type="monotone" dataKey="actual" stroke="#eab308" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4 text-cyan-400">Wind: Actual vs Forecast</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={WIND_DATA}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="hour" stroke="#9CA3AF" tickFormatter={(h) => `${h}:00`} />
              <YAxis stroke="#9CA3AF" />
              <Tooltip contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }} />
              <Legend />
              <Line type="monotone" dataKey="forecast" stroke="#0891b2" strokeDasharray="5 5" dot={false} />
              <Line type="monotone" dataKey="actual" stroke="#22d3ee" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
