import { useState } from 'react';

export default function AnalyticsDashboard() {
  const [period, setPeriod] = useState(30);

  // Demo data for visualization
  const stats = {
    totalEncounters: 1247, autoCoded: 1189, reviewed: 892,
    accuracyRate: 0.924, modificationRate: 0.052, rejectionRate: 0.024,
    avgConfidence: 0.912, avgReviewTime: 145,
  };

  const weeklyTrend = [
    { week: 'W1', accuracy: 0.91, volume: 280 },
    { week: 'W2', accuracy: 0.92, volume: 312 },
    { week: 'W3', accuracy: 0.93, volume: 298 },
    { week: 'W4', accuracy: 0.924, volume: 357 },
  ];

  const topDenialReasons = [
    { reason: 'Documentation insufficiency', count: 12, pct: 38 },
    { reason: 'Medical necessity not met', count: 8, pct: 25 },
    { reason: 'Incorrect code assignment', count: 6, pct: 19 },
    { reason: 'Bundling violation', count: 4, pct: 13 },
    { reason: 'Modifier error', count: 2, pct: 6 },
  ];

  const StatCard = ({ label, value, sub, color }: { label: string; value: string; sub?: string; color: string }) => (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="text-sm text-gray-500">{label}</div>
      <div className={`text-2xl font-bold mt-1 ${color}`}>{value}</div>
      {sub && <div className="text-xs text-gray-400 mt-1">{sub}</div>}
    </div>
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-800">Analytics Dashboard</h2>
        <select value={period} onChange={(e) => setPeriod(Number(e.target.value))} className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm">
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Accuracy Rate" value={`${(stats.accuracyRate * 100).toFixed(1)}%`} sub="Approved without modification" color="text-success-700" />
        <StatCard label="Auto-Coded" value={stats.autoCoded.toLocaleString()} sub={`of ${stats.totalEncounters.toLocaleString()} encounters`} color="text-primary-700" />
        <StatCard label="Avg Confidence" value={`${(stats.avgConfidence * 100).toFixed(1)}%`} sub="AI assignment confidence" color="text-primary-700" />
        <StatCard label="Avg Review Time" value={`${stats.avgReviewTime}s`} sub="Per encounter review" color="text-gray-800" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Weekly trend */}
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Weekly Accuracy Trend</h3>
          <div className="space-y-3">
            {weeklyTrend.map((w) => (
              <div key={w.week} className="flex items-center gap-3">
                <span className="text-sm text-gray-500 w-8">{w.week}</span>
                <div className="flex-1 bg-gray-100 rounded-full h-6 relative overflow-hidden">
                  <div className="bg-primary-500 h-full rounded-full flex items-center justify-end pr-2" style={{ width: `${w.accuracy * 100}%` }}>
                    <span className="text-xs text-white font-medium">{(w.accuracy * 100).toFixed(1)}%</span>
                  </div>
                </div>
                <span className="text-xs text-gray-400 w-16 text-right">{w.volume} enc</span>
              </div>
            ))}
          </div>
        </div>

        {/* Denial reasons */}
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Top Denial Reasons</h3>
          <div className="space-y-3">
            {topDenialReasons.map((d, i) => (
              <div key={i} className="flex items-center gap-3">
                <div className="flex-1">
                  <div className="text-sm text-gray-700">{d.reason}</div>
                  <div className="mt-1 bg-gray-100 rounded-full h-2">
                    <div className="bg-danger-400 h-full rounded-full" style={{ width: `${d.pct}%` }} />
                  </div>
                </div>
                <span className="text-sm font-medium text-gray-700 w-8 text-right">{d.count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Rate breakdown */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <h3 className="font-semibold text-gray-800 mb-4">Review Decision Breakdown</h3>
        <div className="grid grid-cols-3 gap-6">
          <div className="text-center">
            <div className="text-3xl font-bold text-success-700">{(stats.accuracyRate * 100).toFixed(1)}%</div>
            <div className="text-sm text-gray-500 mt-1">Approved (unchanged)</div>
            <div className="mt-2 bg-gray-100 rounded-full h-3"><div className="bg-success-500 h-full rounded-full" style={{ width: `${stats.accuracyRate * 100}%` }} /></div>
          </div>
          <div className="text-center">
            <div className="text-3xl font-bold text-warning-700">{(stats.modificationRate * 100).toFixed(1)}%</div>
            <div className="text-sm text-gray-500 mt-1">Modified</div>
            <div className="mt-2 bg-gray-100 rounded-full h-3"><div className="bg-warning-500 h-full rounded-full" style={{ width: `${stats.modificationRate * 100}%` }} /></div>
          </div>
          <div className="text-center">
            <div className="text-3xl font-bold text-danger-700">{(stats.rejectionRate * 100).toFixed(1)}%</div>
            <div className="text-sm text-gray-500 mt-1">Rejected</div>
            <div className="mt-2 bg-gray-100 rounded-full h-3"><div className="bg-danger-500 h-full rounded-full" style={{ width: `${stats.rejectionRate * 100}%` }} /></div>
          </div>
        </div>
      </div>
    </div>
  );
}
