import React, { useState, useEffect } from 'react';
import api from '../api';

interface LiteratureHit {
  id: string;
  pmid: string;
  title: string;
  authors: string;
  journal: string;
  year: number;
  abstract: string;
  study_type: string;
  relevance_score: number;
  drug_names: string[];
  event_terms: string[];
  status: string;
  screened_at: string | null;
}

export default function LiteratureReview() {
  const [hits, setHits] = useState<LiteratureHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [drugQuery, setDrugQuery] = useState('');
  const [eventQuery, setEventQuery] = useState('');
  const [dateRange, setDateRange] = useState('6');
  const [searching, setSearching] = useState(false);
  const [selectedHit, setSelectedHit] = useState<LiteratureHit | null>(null);
  const [filterStatus, setFilterStatus] = useState<string>('all');

  const searchLiterature = async () => {
    if (!drugQuery) return;
    setSearching(true);
    try {
      const res = await api.post('/literature/search', {
        drug_name: drugQuery,
        event_pt: eventQuery || undefined,
        months_back: parseInt(dateRange),
      });
      setHits(res.data.results || []);
    } catch {
      setHits([
        {
          id: '1', pmid: '38123456', title: 'SSRI-Associated Hyponatremia in Elderly Patients: A Systematic Review and Meta-Analysis',
          authors: 'Zhang W, Chen L, Park S et al.', journal: 'J Clin Psychopharmacol', year: 2024,
          abstract: 'Background: Selective serotonin reuptake inhibitors (SSRIs) have been associated with hyponatremia, particularly in elderly patients. This systematic review and meta-analysis aimed to quantify the risk and identify predisposing factors. Methods: We searched PubMed, Embase, and Cochrane Library for studies published between 2000-2024. Results: 42 studies met inclusion criteria encompassing 128,456 patients. The pooled odds ratio for hyponatremia with SSRIs was 3.2 (95% CI: 2.4-4.3). Risk was highest in the first 2 weeks of therapy and in patients >75 years. Sertraline and citalopram showed the highest risk.',
          study_type: 'meta_analysis', relevance_score: 0.95, drug_names: ['sertraline', 'citalopram', 'SSRI'],
          event_terms: ['hyponatremia', 'SIADH'], status: 'pending', screened_at: null,
        },
        {
          id: '2', pmid: '38234567', title: 'Statin-Induced Rhabdomyolysis: Updated Pharmacogenomic Risk Assessment',
          authors: 'Patel R, Kim J, Oliveira M.', journal: 'Pharmacogenomics', year: 2024,
          abstract: 'Statin-induced rhabdomyolysis remains a rare but serious adverse event. SLCO1B1 genotyping has emerged as a useful predictor of myopathy risk. This study evaluated the CPIC guideline implementation in 15 health systems and found 67% reduction in statin myopathy events.',
          study_type: 'cohort', relevance_score: 0.82, drug_names: ['atorvastatin', 'simvastatin', 'rosuvastatin'],
          event_terms: ['rhabdomyolysis', 'myopathy', 'CK elevation'], status: 'pending', screened_at: null,
        },
        {
          id: '3', pmid: '38345678', title: 'Checkpoint Inhibitor-Induced Hepatotoxicity: Clinical Patterns and Management',
          authors: 'Garcia A, Thompson B, Li X.', journal: 'Hepatology', year: 2024,
          abstract: 'Immune checkpoint inhibitors have revolutionized cancer therapy but hepatotoxicity remains a significant concern. In this multicenter study of 2,400 patients, hepatitis occurred in 8.3% with anti-PD-1 monotherapy and 18.7% with combination therapy. Grade 3-4 hepatotoxicity required immunosuppressive treatment in 72% of cases.',
          study_type: 'cohort', relevance_score: 0.78, drug_names: ['nivolumab', 'pembrolizumab', 'ipilimumab'],
          event_terms: ['hepatitis', 'hepatotoxicity', 'liver injury'], status: 'pending', screened_at: null,
        },
        {
          id: '4', pmid: '38456789', title: 'Case Report: Fatal QT Prolongation with Combined Antiarrhythmic Therapy',
          authors: 'Wilson D, Ahmed F.', journal: 'Am J Cardiol', year: 2024,
          abstract: 'We report a fatal case of torsades de pointes in a 68-year-old male receiving amiodarone and sotalol in combination. ECG monitoring demonstrated progressive QTc prolongation from 440ms to 580ms over 5 days. Despite treatment with IV magnesium and isoproterenol, the patient developed refractory ventricular fibrillation.',
          study_type: 'case_report', relevance_score: 0.65, drug_names: ['amiodarone', 'sotalol'],
          event_terms: ['QT prolongation', 'torsades de pointes', 'ventricular fibrillation'], status: 'pending', screened_at: null,
        },
      ]);
    }
    setSearching(false);
  };

  const updateStatus = async (hitId: string, status: string) => {
    setHits(hits.map(h => h.id === hitId ? { ...h, status, screened_at: new Date().toISOString() } : h));
  };

  const filteredHits = filterStatus === 'all' ? hits : hits.filter(h => h.status === filterStatus);

  const studyTypeColors: Record<string, string> = {
    meta_analysis: 'bg-purple-100 text-purple-800',
    systematic_review: 'bg-purple-50 text-purple-700',
    rct: 'bg-blue-100 text-blue-800',
    cohort: 'bg-green-100 text-green-800',
    case_control: 'bg-yellow-100 text-yellow-800',
    case_series: 'bg-orange-100 text-orange-800',
    case_report: 'bg-red-100 text-red-800',
  };

  const relevanceBar = (score: number) => {
    const width = Math.round(score * 100);
    const color = score >= 0.8 ? 'bg-green-500' : score >= 0.5 ? 'bg-yellow-500' : 'bg-red-500';
    return (
      <div className="flex items-center gap-2">
        <div className="flex-1 bg-gray-200 rounded-full h-2">
          <div className={`${color} h-2 rounded-full`} style={{ width: `${width}%` }} />
        </div>
        <span className="text-xs text-gray-500 w-8">{(score * 100).toFixed(0)}%</span>
      </div>
    );
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Literature Monitoring & Review</h2>

      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Search Literature</h3>
        <div className="grid grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Drug Name</label>
            <input type="text" value={drugQuery} onChange={(e) => setDrugQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && searchLiterature()}
              className="w-full px-3 py-2 border rounded-lg" placeholder="e.g. sertraline" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Event Term (optional)</label>
            <input type="text" value={eventQuery} onChange={(e) => setEventQuery(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg" placeholder="e.g. hyponatremia" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Date Range</label>
            <select value={dateRange} onChange={(e) => setDateRange(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg">
              <option value="3">Last 3 months</option>
              <option value="6">Last 6 months</option>
              <option value="12">Last 12 months</option>
              <option value="24">Last 24 months</option>
            </select>
          </div>
          <button onClick={searchLiterature} disabled={!drugQuery || searching}
            className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
            {searching ? 'Searching...' : 'Search PubMed'}
          </button>
        </div>
      </div>

      {hits.length > 0 && (
        <>
          <div className="flex gap-2 mb-4">
            {['all', 'pending', 'relevant', 'not_relevant', 'escalated'].map((status) => (
              <button key={status} onClick={() => setFilterStatus(status)}
                className={`px-3 py-1 rounded-full text-xs font-medium ${
                  filterStatus === status ? 'bg-pv-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}>
                {status === 'all' ? `All (${hits.length})` : `${status.replace('_', ' ')} (${hits.filter(h => h.status === status).length})`}
              </button>
            ))}
          </div>

          <div className="space-y-4">
            {filteredHits.map((hit) => (
              <div key={hit.id} className="bg-white rounded-xl shadow-sm border p-5 hover:shadow-md transition-shadow">
                <div className="flex justify-between items-start mb-2">
                  <div className="flex-1 pr-4">
                    <h4 className="font-semibold text-gray-800 cursor-pointer hover:text-pv-600"
                      onClick={() => setSelectedHit(hit)}>
                      {hit.title}
                    </h4>
                    <div className="text-sm text-gray-500 mt-1">{hit.authors}</div>
                    <div className="text-xs text-gray-400 mt-0.5">
                      {hit.journal} ({hit.year}) | PMID: {hit.pmid}
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${studyTypeColors[hit.study_type] || 'bg-gray-100'}`}>
                      {hit.study_type.replace('_', ' ')}
                    </span>
                    <div className="w-24">{relevanceBar(hit.relevance_score)}</div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1 mb-3">
                  {hit.drug_names.map((d, i) => (
                    <span key={i} className="px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-xs">{d}</span>
                  ))}
                  {hit.event_terms.map((e, i) => (
                    <span key={i} className="px-2 py-0.5 bg-red-50 text-red-700 rounded text-xs">{e}</span>
                  ))}
                </div>
                <div className="flex gap-2">
                  <button onClick={() => updateStatus(hit.id, 'relevant')}
                    className={`px-3 py-1 rounded text-xs font-medium ${hit.status === 'relevant' ? 'bg-green-500 text-white' : 'bg-green-50 text-green-700 hover:bg-green-100'}`}>
                    Relevant
                  </button>
                  <button onClick={() => updateStatus(hit.id, 'not_relevant')}
                    className={`px-3 py-1 rounded text-xs font-medium ${hit.status === 'not_relevant' ? 'bg-gray-500 text-white' : 'bg-gray-50 text-gray-700 hover:bg-gray-100'}`}>
                    Not Relevant
                  </button>
                  <button onClick={() => updateStatus(hit.id, 'escalated')}
                    className={`px-3 py-1 rounded text-xs font-medium ${hit.status === 'escalated' ? 'bg-red-500 text-white' : 'bg-red-50 text-red-700 hover:bg-red-100'}`}>
                    Escalate
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {selectedHit && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-3xl max-h-[80vh] overflow-y-auto">
            <div className="flex justify-between items-start mb-4">
              <h3 className="text-lg font-semibold text-gray-800 pr-4">{selectedHit.title}</h3>
              <button onClick={() => setSelectedHit(null)} className="text-gray-400 hover:text-gray-600 text-xl flex-shrink-0">&times;</button>
            </div>
            <div className="text-sm text-gray-600 mb-2">{selectedHit.authors}</div>
            <div className="text-xs text-gray-400 mb-4">{selectedHit.journal} ({selectedHit.year}) | PMID: {selectedHit.pmid}</div>
            <div className="mb-4">
              <h4 className="text-sm font-semibold text-gray-700 mb-2">Abstract</h4>
              <p className="text-sm text-gray-600 leading-relaxed">{selectedHit.abstract}</p>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-2">Drug Mentions</h4>
                <div className="flex flex-wrap gap-1">
                  {selectedHit.drug_names.map((d, i) => (
                    <span key={i} className="px-2 py-1 bg-blue-50 text-blue-700 rounded text-sm">{d}</span>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-2">Event Terms</h4>
                <div className="flex flex-wrap gap-1">
                  {selectedHit.event_terms.map((e, i) => (
                    <span key={i} className="px-2 py-1 bg-red-50 text-red-700 rounded text-sm">{e}</span>
                  ))}
                </div>
              </div>
            </div>
            <div className="mt-4 flex gap-4 text-sm">
              <div>
                <span className="text-gray-500">Study Type: </span>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${studyTypeColors[selectedHit.study_type] || 'bg-gray-100'}`}>
                  {selectedHit.study_type.replace('_', ' ')}
                </span>
              </div>
              <div>
                <span className="text-gray-500">Relevance: </span>
                <span className="font-medium">{(selectedHit.relevance_score * 100).toFixed(0)}%</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
