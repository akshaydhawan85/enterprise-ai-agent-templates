import { useEffect, useState } from "react";
import type { Sensor, SensorReading } from "../types";
import { getSensors, getReadings } from "../api";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface Props {
  assetId: string | null;
}

const SENSOR_COLORS: Record<string, string> = {
  vibration: "#ef4444",
  temperature: "#f97316",
  pressure: "#3b82f6",
  current: "#8b5cf6",
  flow_rate: "#22c55e",
  oil_level: "#eab308",
  rpm: "#06b6d4",
  dissolved_gas: "#ec4899",
};

export default function SensorMonitor({ assetId }: Props) {
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [selectedSensor, setSelectedSensor] = useState<Sensor | null>(null);
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!assetId) return;
    getSensors(assetId).then((s) => {
      setSensors(s);
      if (s.length > 0) setSelectedSensor(s[0]);
    });
  }, [assetId]);

  useEffect(() => {
    if (!selectedSensor) return;
    setLoading(true);
    getReadings(selectedSensor.id)
      .then(setReadings)
      .finally(() => setLoading(false));
  }, [selectedSensor]);

  if (!assetId) {
    return (
      <div className="text-center py-20 text-gray-400">
        <p className="text-lg">Select an asset from the Fleet Dashboard to view sensor data</p>
      </div>
    );
  }

  const chartData = readings
    .slice()
    .reverse()
    .map((r) => ({
      time: new Date(r.timestamp).toLocaleTimeString(),
      value: r.value,
      quality: r.quality,
    }));

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Real-Time Sensor Monitor</h2>

      {/* Sensor selector */}
      <div className="flex gap-2 mb-6 flex-wrap">
        {sensors.map((s) => (
          <button
            key={s.id}
            onClick={() => setSelectedSensor(s)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
              selectedSensor?.id === s.id
                ? "bg-brand-600 text-white"
                : "bg-white text-gray-700 border hover:bg-gray-50"
            }`}
          >
            <span
              className="inline-block w-2 h-2 rounded-full mr-2"
              style={{ backgroundColor: SENSOR_COLORS[s.sensor_type] || "#6b7280" }}
            />
            {s.name} ({s.unit})
          </button>
        ))}
      </div>

      {selectedSensor && (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 mb-6">
          {/* Gauge cards */}
          <div className="bg-white rounded-lg shadow p-4">
            <div className="text-xs text-gray-500 uppercase">Latest Value</div>
            <div className="text-3xl font-bold mt-1">
              {readings.length > 0 ? readings[0].value.toFixed(2) : "--"}{" "}
              <span className="text-sm font-normal text-gray-500">{selectedSensor.unit}</span>
            </div>
          </div>
          <div className="bg-white rounded-lg shadow p-4">
            <div className="text-xs text-gray-500 uppercase">Min Threshold</div>
            <div className="text-xl font-semibold mt-1 text-blue-600">
              {selectedSensor.min_threshold?.toFixed(2) ?? "N/A"}
            </div>
          </div>
          <div className="bg-white rounded-lg shadow p-4">
            <div className="text-xs text-gray-500 uppercase">Max Threshold</div>
            <div className="text-xl font-semibold mt-1 text-orange-600">
              {selectedSensor.max_threshold?.toFixed(2) ?? "N/A"}
            </div>
          </div>
          <div className="bg-white rounded-lg shadow p-4">
            <div className="text-xs text-gray-500 uppercase">Failure Threshold</div>
            <div className="text-xl font-semibold mt-1 text-red-600">
              {selectedSensor.failure_threshold?.toFixed(2) ?? "N/A"}
            </div>
          </div>
        </div>
      )}

      {/* Chart */}
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="text-sm font-medium text-gray-700 mb-4">
          {selectedSensor?.name ?? "Sensor"} — Time Series
        </h3>
        {loading ? (
          <p className="text-gray-400 py-10 text-center">Loading readings...</p>
        ) : chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={350}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="value"
                stroke={SENSOR_COLORS[selectedSensor?.sensor_type ?? ""] || "#3b82f6"}
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <p className="text-gray-400 py-10 text-center">No readings available</p>
        )}
      </div>
    </div>
  );
}
