import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";

const TARGETS = [
  { name: "Scope 1+2 Reduction", base: 23600, target: 14160, current: 14800, baseYear: 2020, targetYear: 2030, status: "at_risk", progress: 93.2, sbti: true },
  { name: "Net Zero by 2050", base: 65600, target: 0, current: 47900, baseYear: 2020, targetYear: 2050, status: "on_track", progress: 27.0, sbti: true },
  { name: "100% Renewable Energy", base: 25, target: 100, current: 68, baseYear: 2020, targetYear: 2030, status: "on_track", progress: 57.3, sbti: false },
  { name: "Zero Waste to Landfill", base: 45, target: 95, current: 78, baseYear: 2021, targetYear: 2028, status: "on_track", progress: 66.0, sbti: false },
  { name: "Water Intensity Reduction", base: 350, target: 210, current: 280, baseYear: 2020, targetYear: 2030, status: "at_risk", progress: 50.0, sbti: false },
  { name: "Board Gender Diversity", base: 20, target: 40, current: 35, baseYear: 2021, targetYear: 2025, status: "on_track", progress: 75.0, sbti: false },
];

const TRAJECTORY_DATA = [
  { year: 2020, required: 23600, actual: 23600 },
  { year: 2021, required: 22656, actual: 22100 },
  { year: 2022, required: 21712, actual: 19700 },
  { year: 2023, required: 20768, actual: 17300 },
  { year: 2024, required: 19824, actual: 14800 },
  { year: 2025, required: 18880 },
  { year: 2026, required: 17936 },
  { year: 2027, required: 16992 },
  { year: 2028, required: 16048 },
  { year: 2029, required: 15104 },
  { year: 2030, required: 14160 },
];

const STATUS_STYLES: Record<string, string> = {
  on_track: "bg-emerald-100 text-emerald-700",
  at_risk: "bg-yellow-100 text-yellow-700",
  off_track: "bg-red-100 text-red-700",
  achieved: "bg-blue-100 text-blue-700",
};

export default function TargetProgress() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Target Progress</h2>
        <p className="text-gray-500 mt-1">SBTi-aligned targets with trajectory tracking</p>
      </div>

      {/* Trajectory chart */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Scope 1+2 Trajectory vs Actual (tCO2e)</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={TRAJECTORY_DATA}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="year" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="required" name="Required (Linear)" stroke="#94a3b8" strokeDasharray="5 5" strokeWidth={2} />
            <Line type="monotone" dataKey="actual" name="Actual" stroke="#10b981" strokeWidth={2} dot={{ r: 4 }} connectNulls={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Target cards */}
      <div className="grid grid-cols-2 gap-4">
        {TARGETS.map(t => (
          <div key={t.name} className="bg-white rounded-xl shadow-sm border p-5">
            <div className="flex justify-between items-start mb-3">
              <div>
                <h4 className="font-semibold">{t.name}</h4>
                <p className="text-xs text-gray-400">{t.baseYear} - {t.targetYear}</p>
              </div>
              <span className={`px-2 py-1 rounded text-xs font-medium ${STATUS_STYLES[t.status]}`}>
                {t.status.replace("_", " ")}
              </span>
            </div>

            {/* Progress bar */}
            <div className="w-full bg-gray-200 rounded-full h-2.5 mb-2">
              <div
                className={`h-2.5 rounded-full ${t.status === "on_track" || t.status === "achieved" ? "bg-emerald-500" : t.status === "at_risk" ? "bg-yellow-500" : "bg-red-500"}`}
                style={{ width: `${Math.min(100, t.progress)}%` }}
              />
            </div>

            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Progress: {t.progress}%</span>
              <div className="flex gap-2">
                {t.sbti && <span className="text-xs bg-emerald-50 text-emerald-600 px-1.5 py-0.5 rounded">SBTi</span>}
                <span className="text-gray-400">{t.current.toLocaleString()} / {t.target.toLocaleString()}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
