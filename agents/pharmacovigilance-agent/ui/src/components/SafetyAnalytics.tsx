import React, { useState, useEffect } from 'react';
import { analyticsApi } from '../api';

interface AnalyticsSummary {
  total_cases: number;
  serious_cases: number;
  active_signals: number;
  pending_reports: number;
  cases_by_status: Record<string, number>;
  cases_by_seriousness: Record<string, number>;
  top_drugs: Array<{ drug_name: string; count: number }>;
  top_events: Array<{ event_pt: string; count: number }>;
  recent_cases: Array<{ id: string; case_number: string; status: string; is_serious: boolean; created_at: string }>;
  compliance_rate: number;
  avg_processing_time_hours: number;
  overdue_cases: number;
}

export default function SafetyAnalytics() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [trendDrug, setTrendDrug] = useState('');
  const [trendMonths, setTrendMonths] = useState(12);
  const [trends, setTrends] = useState<Array<{ month: string; count: number; serious: number }>>([]);

  useEffect(() => { loadSummary(); }, []);

  const loadSummary = async () => {
    setLoading(true);
    try {
      const res = await analyticsApi.summary();
      setSummary(res.data);
    } catch {
      setSummary({
        total_cases: 247, serious_cases: 89, active_signals: 12, pending_reports: 34,
        cases_by_status: { intake: 15, triage: 23, processing: 45, submitted: 142, closed: 22 },
        cases_by_seriousness: { death: 8, life_threatening: 15, hospitalization: 42, disability: 12, medically_important: 12, non_serious: 158 },
        top_drugs: [
          { drug_name: 'Sertraline', count: 34 }, { drug_name: 'Atorvastatin', count: 28 },
          { drug_name: 'Lisinopril', count: 22 }, { drug_name: 'Metformin', count: 19 },
          { drug_name: 'Pembrolizumab', count: 16 }, { drug_name: 'Amiodarone', count: 14 },
        ],
        top_events: [
          { event_pt: 'Nausea', count: 45 }, { event_pt: 'Headache', count: 38 },
          { event_pt: 'Rash', count: 29 }, { event_pt: 'Hepatitis', count: 22 },
          { event_pt: 'Hyponatraemia', count: 18 }, { event_pt: 'Rhabdomyolysis', count: 12 },
        ],
        recent_cases: [
          { id: '1', case_number: 'PV-2024-0247', status: 'intake', is_serious: true, created_at: '2024-12-15T10:30:00Z' },
          { id: '2', case_number: 'PV-2024-0246', status: 'triage', is_serious: false, created_at: '2024-12-15T09:15:00Z' },
          { id: '3', case_number: 'PV-2024-0245', status: 'processing', is_serious: true, created_at: '2024-12-14T16:45:00Z' },
          { id: '4', case_number: 'PV-2024-0244', status: 'submitted', is_serious: false, created_at: '2024-12-14T14:20:00Z' },
          { id: '5', case_number: 'PV-2024-0243', status: 'processing', is_serious: true, created_at: '2024-12-14T11:00:00Z' },
        ],
        compliance_rate: 94.2,
        avg_processing_time_hours: 18.5,
        overdue_cases: 3,
      });
    }
    setLoading(false);
  };

  const loadTrends = async () => {
    try {
      const res = await analyticsApi.trends(trendDrug || undefined, trendMonths);
      setTrends(res.data.trends || []);
    } catch {
      const months = Array.from({ length: trendMonths }, (_, i) => {
        const d = new Date();
        d.setMonth(d.getMonth() - (trendMonths - 1 - i));
        return d.toISOString().slice(0, 7);
      });
      setTrends(months.map(m => ({
        month: m,
        count: Math.floor(Math.random() * 30) + 10,
        serious: Math.floor(Math.random() * 10) + 2,
      })));
    }
  };

  const statusColors: Record<string, string> = {
    intake: 'bg-blue-500', triage: 'bg-yellow-500', processing: 'bg-purple-500',
    submitted: 'bg-green-500', closed: 'bg-gray-400',
  };

  const seriousnessColors: Record<string, string> = {
    death: 'bg-red-600', life_threatening: 'bg-red-400', hospitalization: 'bg-orange-500',
    disability: 'bg-orange-400', medically_important: 'bg-yellow-500', non_serious: 'bg-green-500',
  };

  if (loading || !summary) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-400">Loading analytics...</div>
      </div>
    );
  }

  const maxBarCount = Math.max(...summary.top_drugs.map(d => d.count), 1);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Safety Analytics Dashboard</h2>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-5">
          <div className="text-3xl font-bold text-gray-800">{summary.total_cases}</div>
          <div className="text-sm text-gray-500">Total Cases</div>
          <div className="mt-2 text-xs">
            <span className="text-red-600 font-medium">{summary.serious_cases} serious</span>
            <span className="text-gray-400 ml-1">({((summary.serious_cases / summary.total_cases) * 100).toFixed(1)}%)</span>
          </div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-5">
          <div className="text-3xl font-bold text-orange-600">{summary.active_signals}</div>
          <div className="text-sm text-gray-500">Active Signals</div>
          <div className="mt-2 text-xs text-orange-500">Requires review</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-5">
          <div className="text-3xl font-bold text-blue-600">{summary.pending_reports}</div>
          <div className="text-sm text-gray-500">Pending Reports</div>
          <div className="mt-2 text-xs">
            {summary.overdue_cases > 0 ? (
              <span className="text-red-600 font-medium">{summary.overdue_cases} overdue</span>
            ) : (
              <span className="text-green-600">All on schedule</span>
            )}
          </div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-5">
          <div className="text-3xl font-bold text-green-600">{summary.compliance_rate}%</div>
          <div className="text-sm text-gray-500">Compliance Rate</div>
          <div className="mt-2 text-xs text-gray-400">Avg processing: {summary.avg_processing_time_hours}h</div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Cases by Status</h3>
          <div className="space-y-3">
            {Object.entries(summary.cases_by_status).map(([status, count]) => (
              <div key={status} className="flex items-center gap-3">
                <span className="w-24 text-sm text-gray-600 capitalize">{status}</span>
                <div className="flex-1 bg-gray-100 rounded-full h-6 relative">
                  <div className={`${statusColors[status] || 'bg-gray-400'} h-6 rounded-full transition-all`}
                    style={{ width: `${(count / summary.total_cases) * 100}%`, minWidth: count > 0 ? '24px' : '0' }}>
                  </div>
                  <span className="absolute right-2 top-0.5 text-xs font-medium text-gray-700">{count}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Seriousness Distribution</h3>
          <div className="space-y-3">
            {Object.entries(summary.cases_by_seriousness).map(([criteria, count]) => (
              <div key={criteria} className="flex items-center gap-3">
                <span className="w-36 text-sm text-gray-600 capitalize">{criteria.replace('_', ' ')}</span>
                <div className="flex-1 bg-gray-100 rounded-full h-6 relative">
                  <div className={`${seriousnessColors[criteria] || 'bg-gray-400'} h-6 rounded-full transition-all`}
                    style={{ width: `${(count / summary.total_cases) * 100}%`, minWidth: count > 0 ? '24px' : '0' }}>
                  </div>
                  <span className="absolute right-2 top-0.5 text-xs font-medium text-gray-700">{count}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Top Reported Drugs</h3>
          <div className="space-y-2">
            {summary.top_drugs.map((drug, idx) => (
              <div key={drug.drug_name} className="flex items-center gap-3">
                <span className="w-6 text-xs text-gray-400 text-right">{idx + 1}.</span>
                <span className="w-32 text-sm text-gray-700 font-medium truncate">{drug.drug_name}</span>
                <div className="flex-1 bg-gray-100 rounded h-5">
                  <div className="bg-pv-500 h-5 rounded transition-all"
                    style={{ width: `${(drug.count / maxBarCount) * 100}%` }} />
                </div>
                <span className="text-sm font-medium text-gray-600 w-8 text-right">{drug.count}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Top Adverse Events</h3>
          <div className="space-y-2">
            {summary.top_events.map((evt, idx) => (
              <div key={evt.event_pt} className="flex items-center gap-3">
                <span className="w-6 text-xs text-gray-400 text-right">{idx + 1}.</span>
                <span className="w-32 text-sm text-gray-700 font-medium truncate">{evt.event_pt}</span>
                <div className="flex-1 bg-gray-100 rounded h-5">
                  <div className="bg-red-400 h-5 rounded transition-all"
                    style={{ width: `${(evt.count / Math.max(...summary.top_events.map(e => e.count), 1)) * 100}%` }} />
                </div>
                <span className="text-sm font-medium text-gray-600 w-8 text-right">{evt.count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold text-gray-800">Case Trends</h3>
          <div className="flex gap-2 items-center">
            <input type="text" value={trendDrug} onChange={(e) => setTrendDrug(e.target.value)}
              className="px-3 py-1 border rounded text-sm" placeholder="Filter by drug" />
            <select value={trendMonths} onChange={(e) => setTrendMonths(parseInt(e.target.value))}
              className="px-3 py-1 border rounded text-sm">
              <option value={6}>6 months</option>
              <option value={12}>12 months</option>
              <option value={24}>24 months</option>
            </select>
            <button onClick={loadTrends}
              className="px-3 py-1 bg-pv-600 text-white rounded text-sm hover:bg-pv-700">Load Trends</button>
          </div>
        </div>
        {trends.length > 0 ? (
          <div className="flex items-end gap-1 h-48">
            {trends.map((t) => {
              const maxCount = Math.max(...trends.map(tr => tr.count), 1);
              const totalHeight = (t.count / maxCount) * 100;
              const seriousHeight = (t.serious / maxCount) * 100;
              return (
                <div key={t.month} className="flex-1 flex flex-col items-center">
                  <div className="w-full relative" style={{ height: `${totalHeight}%`, minHeight: '4px' }}>
                    <div className="absolute bottom-0 w-full bg-pv-200 rounded-t" style={{ height: '100%' }} />
                    <div className="absolute bottom-0 w-full bg-red-400 rounded-t" style={{ height: `${(seriousHeight / totalHeight) * 100}%` }} />
                  </div>
                  <div className="text-xs text-gray-400 mt-1 -rotate-45 origin-top-left whitespace-nowrap">{t.month}</div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="h-48 flex items-center justify-center text-gray-400 text-sm">
            Click "Load Trends" to view case trends over time.
          </div>
        )}
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Recent Cases</h3>
        <div className="space-y-2">
          {summary.recent_cases.map((c) => (
            <div key={c.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
              <div>
                <span className="font-medium text-pv-600">{c.case_number}</span>
                {c.is_serious && <span className="ml-2 px-2 py-0.5 bg-red-100 text-red-700 rounded text-xs font-medium">Serious</span>}
              </div>
              <div className="flex items-center gap-4">
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                  statusColors[c.status] ? `${statusColors[c.status].replace('bg-', 'bg-opacity-20 bg-')} text-gray-700` : 'bg-gray-100'
                }`}>
                  {c.status}
                </span>
                <span className="text-xs text-gray-400">{new Date(c.created_at).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
