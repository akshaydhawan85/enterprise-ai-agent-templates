import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { listCases, getPortfolioSummary } from '../api';
import { Case, PortfolioSummary, RISK_COLORS, RiskLevel } from '../types';

const fmt = (n: number) => {
  if (n >= 1_000_000_000) return `$${(n / 1_000_000_000).toFixed(1)}B`;
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
};

const TYPE_COLORS: Record<string, string> = {
  employment: '#3b82f6', patent: '#8b5cf6', securities: '#ef4444',
  product_liability: '#f59e0b', contract: '#10b981', antitrust: '#ec4899',
  tort: '#6366f1', regulatory: '#14b8a6', ip_other: '#a855f7', class_action: '#f97316',
};

export default function PortfolioDashboard() {
  const [cases, setCases] = useState<Case[]>([]);
  const [portfolio, setPortfolio] = useState<PortfolioSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      listCases({ page: 1, page_size: 100 }).catch(() => ({ cases: [], total: 0 })),
      getPortfolioSummary().catch(() => null),
    ]).then(([casesData, portfolioData]) => {
      setCases(casesData.cases || []);
      setPortfolio(portfolioData);
    }).finally(() => setLoading(false));
  }, []);

  const typeData = portfolio ? Object.entries(portfolio.by_type).map(([name, count]) => ({
    name: name.replace('_', ' '), value: count, color: TYPE_COLORS[name] || '#6b7280',
  })) : [];

  const riskData = portfolio ? Object.entries(portfolio.by_risk_level).map(([level, count]) => ({
    name: level, value: count, color: RISK_COLORS[level as RiskLevel] || '#6b7280',
  })) : [];

  if (loading) return <div className="text-center py-12 text-gray-500">Loading portfolio...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Portfolio Dashboard</h1>
        <Link to="/cases/new" className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm font-medium">
          + New Case
        </Link>
      </div>

      {/* Summary metrics */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Total Cases</div>
          <div className="text-2xl font-bold">{portfolio?.total_cases || cases.length}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Active Cases</div>
          <div className="text-2xl font-bold text-blue-600">{portfolio?.active_cases || 0}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Total Claimed</div>
          <div className="text-2xl font-bold">{fmt(portfolio?.total_claimed_damages || 0)}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Expected Exposure</div>
          <div className="text-2xl font-bold text-red-600">{fmt(portfolio?.total_expected_exposure || 0)}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Total Reserves</div>
          <div className="text-2xl font-bold text-green-600">{fmt(portfolio?.total_reserves || 0)}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-xs text-gray-500 mb-1">Reserve Adequacy</div>
          <div className="text-2xl font-bold">{((portfolio?.reserve_adequacy_ratio || 0) * 100).toFixed(0)}%</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-xl shadow p-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Cases by Type</h3>
          {typeData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={typeData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label={(e) => `${e.name}: ${e.value}`}>
                  {typeData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : <div className="text-center py-12 text-gray-400">No case data available</div>}
        </div>
        <div className="bg-white rounded-xl shadow p-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Risk Distribution</h3>
          {riskData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={riskData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" name="Cases">
                  {riskData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="text-center py-12 text-gray-400">No risk data available</div>}
        </div>
      </div>

      {/* Top Exposures */}
      {portfolio?.top_exposures && portfolio.top_exposures.length > 0 && (
        <div className="bg-white rounded-xl shadow p-6 mb-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Top Exposure Matters</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left">
                  <th className="py-2 font-medium text-gray-600">Case</th>
                  <th className="py-2 font-medium text-gray-600">Type</th>
                  <th className="py-2 font-medium text-gray-600 text-right">Exposure</th>
                  <th className="py-2 font-medium text-gray-600 text-right">Reserve</th>
                  <th className="py-2 font-medium text-gray-600">Risk</th>
                  <th className="py-2 font-medium text-gray-600 text-right">Score</th>
                </tr>
              </thead>
              <tbody>
                {portfolio.top_exposures.map((exp, i) => (
                  <tr key={i} className="border-b border-gray-100">
                    <td className="py-2">
                      <div className="font-medium">{exp.case_number}</div>
                      <div className="text-xs text-gray-500">{exp.title}</div>
                    </td>
                    <td className="py-2 capitalize">{exp.case_type.replace('_', ' ')}</td>
                    <td className="py-2 text-right font-medium">{fmt(exp.expected_exposure)}</td>
                    <td className="py-2 text-right">{fmt(exp.reserve_amount)}</td>
                    <td className="py-2">
                      <span className="px-2 py-0.5 rounded-full text-xs font-medium capitalize"
                        style={{ backgroundColor: `${RISK_COLORS[exp.risk_level as RiskLevel]}20`, color: RISK_COLORS[exp.risk_level as RiskLevel] }}>
                        {exp.risk_level}
                      </span>
                    </td>
                    <td className="py-2 text-right font-medium">{exp.risk_score.toFixed(0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Cases list */}
      <div className="bg-white rounded-xl shadow p-6">
        <h3 className="text-sm font-semibold text-gray-700 mb-3">All Cases</h3>
        {cases.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left">
                  <th className="py-2 font-medium text-gray-600">Case #</th>
                  <th className="py-2 font-medium text-gray-600">Title</th>
                  <th className="py-2 font-medium text-gray-600">Type</th>
                  <th className="py-2 font-medium text-gray-600">Status</th>
                  <th className="py-2 font-medium text-gray-600 text-right">Claimed</th>
                  <th className="py-2 font-medium text-gray-600">Actions</th>
                </tr>
              </thead>
              <tbody>
                {cases.map(c => (
                  <tr key={c.id} className="border-b border-gray-100 hover:bg-gray-50">
                    <td className="py-2 font-medium">{c.case_number}</td>
                    <td className="py-2">{c.title}</td>
                    <td className="py-2 capitalize">{c.case_type.replace('_', ' ')}</td>
                    <td className="py-2 capitalize">{c.status}</td>
                    <td className="py-2 text-right">{fmt(c.claimed_damages)}</td>
                    <td className="py-2">
                      <div className="flex gap-2">
                        <Link to={`/cases/${c.id}/risk`} className="text-blue-600 hover:underline text-xs">Risk</Link>
                        <Link to={`/cases/${c.id}/damages`} className="text-purple-600 hover:underline text-xs">Damages</Link>
                        <Link to={`/cases/${c.id}/settlement`} className="text-yellow-600 hover:underline text-xs">Settlement</Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-center py-8 text-gray-400">
            No cases yet. <Link to="/cases/new" className="text-blue-600 hover:underline">Create your first case</Link>
          </div>
        )}
      </div>
    </div>
  );
}
