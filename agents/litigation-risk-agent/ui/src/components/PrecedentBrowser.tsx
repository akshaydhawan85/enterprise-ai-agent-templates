import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getCase } from '../api';
import { Case } from '../types';

interface PrecedentResult {
  precedent_name: string;
  citation: string;
  court: string;
  year: number;
  jurisdiction: string;
  outcome: string;
  damages_awarded: number;
  key_holding: string;
  similarity_score: number;
  matching_factors: string[];
  distinguishing_factors: string[];
}

export default function PrecedentBrowser() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [precedents, setPrecedents] = useState<PrecedentResult[]>([]);
  const [stats, setStats] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    getCase(id).then(c => {
      setCaseData(c);
      // Simulate precedent search results (would call API in production)
      const mockPrecedents: PrecedentResult[] = [
        { precedent_name: 'Smith v. BigCorp', citation: '2023 WL 1234567', court: 'S.D.N.Y.', year: 2023, jurisdiction: 'NY', outcome: 'plaintiff_win', damages_awarded: 2500000, key_holding: 'Hostile work environment: pervasive pattern proven', similarity_score: 0.85, matching_factors: ['hostile_work_environment', 'Title_VII'], distinguishing_factors: ['class_action'] },
        { precedent_name: 'Jones v. TechCo', citation: '2022 WL 9876543', court: 'N.D. Cal.', year: 2022, jurisdiction: 'CA', outcome: 'settled', damages_awarded: 15000000, key_holding: 'Statistical evidence of disparate impact', similarity_score: 0.72, matching_factors: ['disparate_impact', 'statistical_evidence'], distinguishing_factors: ['promotion'] },
        { precedent_name: 'Davis v. FinGroup', citation: '2021 WL 5551234', court: 'D. Del.', year: 2021, jurisdiction: 'DE', outcome: 'plaintiff_win', damages_awarded: 850000, key_holding: 'Pretext shown through inconsistent reasons', similarity_score: 0.65, matching_factors: ['pretext', 'termination'], distinguishing_factors: ['age_discrimination'] },
        { precedent_name: 'Wal-Mart v. Dukes', citation: '564 U.S. 338', court: 'Supreme Court', year: 2011, jurisdiction: 'federal', outcome: 'defendant_win', damages_awarded: 0, key_holding: 'Class certification denied: no common policy', similarity_score: 0.58, matching_factors: ['class_action', 'commonality'], distinguishing_factors: ['nationwide_class'] },
      ];
      setPrecedents(mockPrecedents);
      setStats({
        total_cases: 4, plaintiff_win_rate: 0.5, defendant_win_rate: 0.25, settlement_rate: 0.25,
        average_damages_awarded: 4587500, median_damages_awarded: 1675000,
      });
    }).catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const outcomeColor = (outcome: string) => {
    if (outcome === 'plaintiff_win') return 'text-red-600 bg-red-50';
    if (outcome === 'defendant_win') return 'text-green-600 bg-green-50';
    if (outcome === 'settled') return 'text-yellow-600 bg-yellow-50';
    return 'text-gray-600 bg-gray-50';
  };

  const fmt = (n: number) => n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(1)}M` : n >= 1_000 ? `$${(n / 1_000).toFixed(0)}K` : `$${n}`;

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Precedent Browser</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      {/* Outcome statistics */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-4 text-center">
          <div className="text-xs text-gray-500">Total Precedents</div>
          <div className="text-2xl font-bold">{stats.total_cases || 0}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4 text-center">
          <div className="text-xs text-gray-500">Plaintiff Win Rate</div>
          <div className="text-2xl font-bold text-red-600">{((stats.plaintiff_win_rate || 0) * 100).toFixed(0)}%</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4 text-center">
          <div className="text-xs text-gray-500">Defense Win Rate</div>
          <div className="text-2xl font-bold text-green-600">{((stats.defendant_win_rate || 0) * 100).toFixed(0)}%</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4 text-center">
          <div className="text-xs text-gray-500">Settlement Rate</div>
          <div className="text-2xl font-bold text-yellow-600">{((stats.settlement_rate || 0) * 100).toFixed(0)}%</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4 text-center">
          <div className="text-xs text-gray-500">Avg. Damages</div>
          <div className="text-2xl font-bold text-blue-600">{fmt(stats.average_damages_awarded || 0)}</div>
        </div>
      </div>

      {/* Precedent cards */}
      <div className="space-y-4 mb-6">
        {precedents.map((p, i) => (
          <div key={i} className="bg-white rounded-xl shadow p-5">
            <div className="flex justify-between items-start mb-3">
              <div>
                <h3 className="font-semibold text-gray-900">{p.precedent_name}</h3>
                <div className="text-sm text-gray-500">{p.citation} | {p.court} ({p.year})</div>
              </div>
              <div className="flex items-center gap-3">
                <div className="text-sm font-medium">
                  Similarity: <span className="text-blue-600">{(p.similarity_score * 100).toFixed(0)}%</span>
                </div>
                <span className={`px-2 py-1 rounded-full text-xs font-medium capitalize ${outcomeColor(p.outcome)}`}>
                  {p.outcome.replace('_', ' ')}
                </span>
              </div>
            </div>
            <p className="text-sm text-gray-700 mb-3">{p.key_holding}</p>
            {p.damages_awarded > 0 && (
              <div className="text-sm text-gray-600 mb-2">Damages Awarded: <span className="font-medium">{fmt(p.damages_awarded)}</span></div>
            )}
            <div className="flex gap-4 text-xs">
              {p.matching_factors.length > 0 && (
                <div>
                  <span className="font-medium text-green-700">Matching: </span>
                  {p.matching_factors.map((f, j) => (
                    <span key={j} className="inline-block bg-green-50 text-green-700 px-2 py-0.5 rounded mr-1">{f}</span>
                  ))}
                </div>
              )}
              {p.distinguishing_factors.length > 0 && (
                <div>
                  <span className="font-medium text-orange-700">Distinguishing: </span>
                  {p.distinguishing_factors.map((f, j) => (
                    <span key={j} className="inline-block bg-orange-50 text-orange-700 px-2 py-0.5 rounded mr-1">{f}</span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="flex gap-3 text-sm">
        <Link to={`/cases/${id}/risk`} className="px-4 py-2 bg-red-100 text-red-700 rounded-lg hover:bg-red-200">Risk Scorecard</Link>
        <Link to={`/cases/${id}/damages`} className="px-4 py-2 bg-purple-100 text-purple-700 rounded-lg hover:bg-purple-200">Damages</Link>
      </div>
    </div>
  );
}
