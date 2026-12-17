import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts';
import { getCase, getRiskAssessments, assessRisk } from '../api';
import { Case, RiskAssessment, RISK_COLORS, RiskLevel } from '../types';

const FACTOR_LABELS: Record<string, string> = {
  legal_theory_strength: 'Legal Theory', factual_support: 'Factual Support',
  adverse_evidence: 'Adverse Evidence', comparative_fault: 'Comp. Fault',
  damages_quantum: 'Damages Quantum', damages_certainty: 'Damages Certainty',
  punitive_risk: 'Punitive Risk', fee_shifting: 'Fee Shifting',
  jurisdiction_favorability: 'Jurisdiction', judge_history: 'Judge History',
  litigation_stage: 'Lit. Stage', class_certification_risk: 'Class Cert.',
  publicity_risk: 'Publicity', regulatory_exposure: 'Regulatory',
  precedent_risk: 'Precedent Risk', business_impact: 'Business Impact',
};

const CATEGORIES = {
  liability: ['legal_theory_strength', 'factual_support', 'adverse_evidence', 'comparative_fault'],
  damages: ['damages_quantum', 'damages_certainty', 'punitive_risk', 'fee_shifting'],
  procedural: ['jurisdiction_favorability', 'judge_history', 'litigation_stage', 'class_certification_risk'],
  strategic: ['publicity_risk', 'regulatory_exposure', 'precedent_risk', 'business_impact'],
};

export default function RiskScorecard() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [assessments, setAssessments] = useState<RiskAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [assessing, setAssessing] = useState(false);
  const [factors, setFactors] = useState<Record<string, number>>({});

  useEffect(() => {
    if (!id) return;
    Promise.all([getCase(id), getRiskAssessments(id)])
      .then(([c, a]) => { setCaseData(c); setAssessments(a); if (a.length > 0) setFactors(a[0].factors); })
      .catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const handleAssess = async () => {
    if (!id) return;
    setAssessing(true);
    try {
      const result = await assessRisk({ case_id: id, factors: Object.keys(factors).length > 0 ? factors : undefined });
      setAssessments(prev => [result, ...prev]);
      setFactors(result.factors);
    } catch (err) { console.error(err); }
    finally { setAssessing(false); }
  };

  const latest = assessments[0];
  const riskLevel = (latest?.risk_level || 'moderate') as RiskLevel;
  const riskColor = RISK_COLORS[riskLevel] || '#6b7280';

  const radarData = latest ? Object.entries(latest.factors).map(([key, val]) => ({
    factor: FACTOR_LABELS[key] || key, value: val as number, fullMark: 10,
  })) : [];

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Risk Scorecard</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        {/* Score card */}
        <div className="bg-white rounded-xl shadow p-6 text-center">
          <div className="text-6xl font-bold mb-2" style={{ color: riskColor }}>
            {latest?.overall_score?.toFixed(0) || '--'}
          </div>
          <div className="text-lg font-semibold capitalize" style={{ color: riskColor }}>
            {riskLevel} Risk
          </div>
          <div className="text-sm text-gray-500 mt-1">
            Confidence: {latest ? (latest.confidence * 100).toFixed(0) : '--'}%
          </div>
          <button onClick={handleAssess} disabled={assessing}
            className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 text-sm">
            {assessing ? 'Assessing...' : 'Run Assessment'}
          </button>
        </div>

        {/* Radar chart */}
        <div className="bg-white rounded-xl shadow p-6 lg:col-span-2">
          <h3 className="text-sm font-semibold text-gray-700 mb-2">Factor Analysis</h3>
          {radarData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <RadarChart data={radarData}>
                <PolarGrid />
                <PolarAngleAxis dataKey="factor" tick={{ fontSize: 9 }} />
                <PolarRadiusAxis angle={30} domain={[0, 10]} tick={{ fontSize: 10 }} />
                <Radar name="Risk" dataKey="value" stroke={riskColor} fill={riskColor} fillOpacity={0.3} />
                <Tooltip />
              </RadarChart>
            </ResponsiveContainer>
          ) : <div className="text-center py-12 text-gray-400">No assessment yet. Click "Run Assessment" to begin.</div>}
        </div>
      </div>

      {/* Factor details by category */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        {Object.entries(CATEGORIES).map(([catName, catFactors]) => (
          <div key={catName} className="bg-white rounded-xl shadow p-4">
            <h3 className="text-sm font-semibold text-gray-700 capitalize mb-3">{catName} Factors</h3>
            <div className="space-y-2">
              {catFactors.map(f => {
                const val = (latest?.factors as any)?.[f] || 5;
                const pct = ((val - 1) / 9) * 100;
                const barColor = pct > 66 ? '#ef4444' : pct > 33 ? '#f59e0b' : '#10b981';
                return (
                  <div key={f}>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-gray-600">{FACTOR_LABELS[f]}</span>
                      <span className="font-medium">{val.toFixed(1)}</span>
                    </div>
                    <div className="w-full bg-gray-100 rounded-full h-2">
                      <div className="h-2 rounded-full transition-all" style={{ width: `${pct}%`, backgroundColor: barColor }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Recommendations */}
      {latest?.recommendations && latest.recommendations.length > 0 && (
        <div className="bg-white rounded-xl shadow p-6 mb-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Recommendations</h3>
          <ul className="space-y-2">
            {latest.recommendations.map((rec, i) => (
              <li key={i} className="flex gap-2 text-sm">
                <span className="text-blue-600 font-bold mt-0.5">&#8226;</span>
                <span className="text-gray-700">{rec}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Navigation links */}
      <div className="flex gap-3 text-sm">
        <Link to={`/cases/${id}/damages`} className="px-4 py-2 bg-purple-100 text-purple-700 rounded-lg hover:bg-purple-200">Damages Analysis</Link>
        <Link to={`/cases/${id}/precedents`} className="px-4 py-2 bg-green-100 text-green-700 rounded-lg hover:bg-green-200">Precedents</Link>
        <Link to={`/cases/${id}/settlement`} className="px-4 py-2 bg-yellow-100 text-yellow-700 rounded-lg hover:bg-yellow-200">Settlement</Link>
        <Link to={`/cases/${id}/reserves`} className="px-4 py-2 bg-blue-100 text-blue-700 rounded-lg hover:bg-blue-200">Reserves</Link>
        <Link to={`/cases/${id}/scenarios`} className="px-4 py-2 bg-pink-100 text-pink-700 rounded-lg hover:bg-pink-200">Scenarios</Link>
      </div>
    </div>
  );
}
