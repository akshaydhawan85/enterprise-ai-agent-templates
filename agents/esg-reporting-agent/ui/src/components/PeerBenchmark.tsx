import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Legend, Tooltip } from "recharts";

const RADAR_DATA = [
  { metric: "Emissions Intensity", organization: 72, peer_median: 50, top_quartile: 85 },
  { metric: "Renewable Energy", organization: 68, peer_median: 55, top_quartile: 85 },
  { metric: "Waste Diversion", organization: 78, peer_median: 65, top_quartile: 90 },
  { metric: "Water Efficiency", organization: 55, peer_median: 50, top_quartile: 75 },
  { metric: "Diversity", organization: 65, peer_median: 42, top_quartile: 55 },
  { metric: "Board Independence", organization: 80, peer_median: 72, top_quartile: 90 },
  { metric: "Safety (TRIR)", organization: 82, peer_median: 60, top_quartile: 88 },
  { metric: "Training Hours", organization: 60, peer_median: 50, top_quartile: 78 },
];

const DETAIL_TABLE = [
  { metric: "Emissions Intensity", value: 18.5, median: 25.0, percentile: 72, rating: "leader" },
  { metric: "Renewable Energy %", value: 68, median: 55, percentile: 68, rating: "above_average" },
  { metric: "Waste Diversion %", value: 82, median: 70, percentile: 78, rating: "leader" },
  { metric: "Water Intensity", value: 120, median: 150, percentile: 65, rating: "above_average" },
  { metric: "Employee Turnover %", value: 12, median: 15, percentile: 62, rating: "above_average" },
  { metric: "Diversity %", value: 42, median: 35, percentile: 65, rating: "above_average" },
  { metric: "Board Independence %", value: 85, median: 78, percentile: 72, rating: "leader" },
  { metric: "Safety Incident Rate", value: 1.2, median: 2.5, percentile: 82, rating: "leader" },
];

const RATING_STYLES: Record<string, string> = {
  leader: "bg-emerald-100 text-emerald-700",
  above_average: "bg-blue-100 text-blue-700",
  below_average: "bg-yellow-100 text-yellow-700",
  laggard: "bg-red-100 text-red-700",
};

export default function PeerBenchmark() {
  const overallPercentile = Math.round(DETAIL_TABLE.reduce((s, d) => s + d.percentile, 0) / DETAIL_TABLE.length);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Peer Benchmark</h2>
        <p className="text-gray-500 mt-1">ESG performance comparison against technology industry peers</p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6 flex items-center justify-between">
        <div>
          <div className="text-sm text-gray-500">Overall Peer Percentile</div>
          <div className="text-4xl font-bold text-emerald-600">{overallPercentile}th</div>
        </div>
        <div className="flex gap-6">
          <div className="text-center">
            <div className="text-2xl font-bold text-emerald-600">{DETAIL_TABLE.filter(d => d.rating === "leader").length}</div>
            <div className="text-xs text-gray-500">Leader</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-blue-600">{DETAIL_TABLE.filter(d => d.rating === "above_average").length}</div>
            <div className="text-xs text-gray-500">Above Avg</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-yellow-600">{DETAIL_TABLE.filter(d => d.rating === "below_average").length}</div>
            <div className="text-xs text-gray-500">Below Avg</div>
          </div>
        </div>
      </div>

      {/* Radar chart */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Performance Radar</h3>
        <ResponsiveContainer width="100%" height={400}>
          <RadarChart data={RADAR_DATA}>
            <PolarGrid />
            <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
            <PolarRadiusAxis angle={90} domain={[0, 100]} />
            <Radar name="Organization" dataKey="organization" stroke="#10b981" fill="#10b981" fillOpacity={0.3} />
            <Radar name="Peer Median" dataKey="peer_median" stroke="#94a3b8" fill="#94a3b8" fillOpacity={0.1} />
            <Radar name="Top Quartile" dataKey="top_quartile" stroke="#6366f1" fill="none" strokeDasharray="5 5" />
            <Legend />
            <Tooltip />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      {/* Detail table */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Detailed Comparison</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-gray-500">
              <th className="pb-3">Metric</th>
              <th className="pb-3">Your Value</th>
              <th className="pb-3">Peer Median</th>
              <th className="pb-3">Percentile</th>
              <th className="pb-3">Rating</th>
            </tr>
          </thead>
          <tbody>
            {DETAIL_TABLE.map(d => (
              <tr key={d.metric} className="border-b last:border-0">
                <td className="py-3 font-medium">{d.metric}</td>
                <td className="py-3">{d.value}</td>
                <td className="py-3 text-gray-500">{d.median}</td>
                <td className="py-3">{d.percentile}th</td>
                <td className="py-3">
                  <span className={`px-2 py-1 rounded text-xs font-medium capitalize ${RATING_STYLES[d.rating]}`}>
                    {d.rating.replace("_", " ")}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
