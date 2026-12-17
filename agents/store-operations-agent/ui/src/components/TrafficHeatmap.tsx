import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ComposedChart, Line } from "recharts";
import { forecastTraffic } from "../api";
import type { TrafficForecast } from "../types";

interface Props {
  storeId: string;
}

export function TrafficHeatmap({ storeId }: Props) {
  const [forecast, setForecast] = useState<TrafficForecast | null>(null);
  const [loading, setLoading] = useState(false);
  const [forecastDate, setForecastDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().split("T")[0];
  });

  const loadForecast = async () => {
    setLoading(true);
    try {
      const data = await forecastTraffic(storeId, forecastDate);
      setForecast(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadForecast();
  }, [storeId, forecastDate]);

  const formatHour = (h: number) => {
    const ampm = h >= 12 ? "PM" : "AM";
    const h12 = h > 12 ? h - 12 : h === 0 ? 12 : h;
    return `${h12}${ampm}`;
  };

  const heatColor = (traffic: number, max: number): string => {
    if (max === 0) return "bg-gray-100";
    const ratio = traffic / max;
    if (ratio >= 0.8) return "bg-red-400 text-white";
    if (ratio >= 0.6) return "bg-orange-300";
    if (ratio >= 0.4) return "bg-yellow-200";
    if (ratio >= 0.2) return "bg-green-100";
    return "bg-gray-100";
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Traffic Forecast & Heatmap</h2>
        <div className="flex gap-3 items-center">
          <label className="text-sm text-gray-500">Forecast date:</label>
          <input
            type="date"
            value={forecastDate}
            onChange={(e) => setForecastDate(e.target.value)}
            className="text-sm border border-gray-300 rounded-md px-3 py-1.5"
          />
        </div>
      </div>

      {loading && <p className="text-gray-400">Loading forecast...</p>}

      {forecast && (
        <>
          {/* Summary */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Total Predicted Traffic</p>
              <p className="text-2xl font-bold text-gray-900">{forecast.total_predicted_traffic.toLocaleString()}</p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Peak Hours</p>
              <p className="text-lg font-bold text-gray-900">
                {forecast.peak_hours.map(formatHour).join(", ") || "None"}
              </p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Staffing Gaps</p>
              <p className="text-2xl font-bold text-amber-600">
                {forecast.hourly_forecast.filter((h) => (h.staffing_gap || 0) > 0).length} hours
              </p>
            </div>
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
              <p className="text-sm text-gray-500">Forecast Date</p>
              <p className="text-lg font-bold text-gray-900">{forecast.forecast_date}</p>
            </div>
          </div>

          {/* Heatmap grid */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
            <h3 className="font-medium text-gray-900 mb-4">Hourly Traffic Heatmap</h3>
            <div className="flex gap-1 overflow-x-auto pb-2">
              {forecast.hourly_forecast.map((h) => {
                const maxTraffic = Math.max(...forecast.hourly_forecast.map((f) => f.predicted_traffic));
                return (
                  <div key={h.hour} className="text-center flex-shrink-0">
                    <div className="text-xs text-gray-500 mb-1">{formatHour(h.hour)}</div>
                    <div
                      className={`w-14 h-14 rounded flex items-center justify-center text-xs font-bold ${heatColor(
                        h.predicted_traffic,
                        maxTraffic
                      )}`}
                    >
                      {h.predicted_traffic}
                    </div>
                    {h.is_peak && <div className="text-xs text-red-500 mt-0.5 font-medium">PEAK</div>}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Traffic + Staffing chart */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
            <h3 className="font-medium text-gray-900 mb-4">Traffic vs Staffing</h3>
            <ResponsiveContainer width="100%" height={300}>
              <ComposedChart data={forecast.hourly_forecast.map((h) => ({ ...h, hour_label: formatHour(h.hour) }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="hour_label" tick={{ fontSize: 12 }} />
                <YAxis yAxisId="traffic" orientation="left" tickFormatter={(v) => v.toString()} />
                <YAxis yAxisId="staff" orientation="right" />
                <Tooltip />
                <Bar yAxisId="traffic" dataKey="predicted_traffic" fill="#93c5fd" name="Predicted Traffic" radius={[4, 4, 0, 0]} />
                <Line yAxisId="staff" dataKey="recommended_staff" stroke="#ef4444" name="Recommended Staff" strokeWidth={2} dot />
                <Line yAxisId="staff" dataKey="scheduled_staff" stroke="#22c55e" name="Scheduled Staff" strokeWidth={2} dot />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          {/* Staffing gap table */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200">
            <div className="px-4 py-3 border-b border-gray-200">
              <h3 className="font-medium text-gray-900">Hourly Detail</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-gray-500">Hour</th>
                    <th className="px-4 py-2 text-right text-gray-500">Predicted Traffic</th>
                    <th className="px-4 py-2 text-right text-gray-500">Predicted Txns</th>
                    <th className="px-4 py-2 text-right text-gray-500">Recommended Staff</th>
                    <th className="px-4 py-2 text-right text-gray-500">Scheduled Staff</th>
                    <th className="px-4 py-2 text-right text-gray-500">Gap</th>
                  </tr>
                </thead>
                <tbody>
                  {forecast.hourly_forecast.map((h) => (
                    <tr key={h.hour} className={`border-t border-gray-100 ${h.is_peak ? "bg-amber-50" : "hover:bg-gray-50"}`}>
                      <td className="px-4 py-2 font-medium">{formatHour(h.hour)}</td>
                      <td className="px-4 py-2 text-right">{h.predicted_traffic}</td>
                      <td className="px-4 py-2 text-right">{h.predicted_transactions}</td>
                      <td className="px-4 py-2 text-right">{h.recommended_staff ?? "--"}</td>
                      <td className="px-4 py-2 text-right">{h.scheduled_staff ?? "--"}</td>
                      <td className={`px-4 py-2 text-right font-medium ${(h.staffing_gap || 0) > 0 ? "text-red-600" : "text-green-600"}`}>
                        {h.staffing_gap !== undefined ? (h.staffing_gap > 0 ? `+${h.staffing_gap}` : h.staffing_gap) : "--"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
