import React, { useState } from 'react';
import api from '../api';

interface MedDRATerm {
  pt_code: string;
  pt_name: string;
  soc: string;
  hlgt: string;
  hlt: string;
  llts: string[];
}

export default function MedDRABrowser() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<MedDRATerm[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedTerm, setSelectedTerm] = useState<MedDRATerm | null>(null);
  const [browseLevel, setBrowseLevel] = useState<'soc' | 'hlgt' | 'hlt' | 'pt'>('soc');

  const socHierarchy: Record<string, string[]> = {
    'Blood and lymphatic system disorders': ['Anaemias nonhaemolytic and marrow depression', 'Coagulopathies and bleeding diatheses'],
    'Cardiac disorders': ['Cardiac arrhythmias', 'Heart failures', 'Coronary artery disorders'],
    'Gastrointestinal disorders': ['Gastrointestinal motility and defaecation conditions', 'Nausea and vomiting symptoms'],
    'General disorders': ['General system disorders NEC', 'Body temperature conditions'],
    'Hepatobiliary disorders': ['Hepatocellular damage and hepatitis', 'Hepatic and hepatobiliary disorders'],
    'Immune system disorders': ['Allergic conditions', 'Autoimmune disorders'],
    'Investigations': ['Hepatobiliary investigations', 'Physical examination topics'],
    'Metabolism and nutrition disorders': ['Electrolyte and fluid balance conditions', 'Glucose metabolism disorders'],
    'Musculoskeletal disorders': ['Muscle disorders', 'Bone disorders'],
    'Nervous system disorders': ['Headaches', 'Neurological disorders NEC', 'Seizures'],
    'Psychiatric disorders': ['Depressed mood disorders', 'Anxiety disorders', 'Suicidal and self-injurious behaviour'],
    'Renal and urinary disorders': ['Renal disorders (excl nephropathies)', 'Renal failure and impairment'],
    'Respiratory disorders': ['Bronchospasm and obstruction', 'Respiratory failures'],
    'Skin and subcutaneous tissue disorders': ['Angioedema and urticaria', 'Rashes, eruptions and exanthems'],
    'Vascular disorders': ['Embolism and thrombosis', 'Vascular hypotensive disorders'],
  };

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.get('/meddra/search', { params: { query: query.trim(), limit: 50 } });
      setResults(res.data.results || []);
    } catch {
      const mockResults: MedDRATerm[] = [
        { pt_code: '10019211', pt_name: 'Headache', soc: 'Nervous system disorders', hlgt: 'Headaches', hlt: 'Headaches NEC', llts: ['Headache', 'Head pain', 'Cephalgia'] },
        { pt_code: '10028813', pt_name: 'Nausea', soc: 'Gastrointestinal disorders', hlgt: 'Nausea and vomiting symptoms', hlt: 'Nausea and vomiting NEC', llts: ['Nausea', 'Feeling sick', 'Queasy'] },
        { pt_code: '10047700', pt_name: 'Vomiting', soc: 'Gastrointestinal disorders', hlgt: 'Nausea and vomiting symptoms', hlt: 'Vomiting NEC', llts: ['Vomiting', 'Emesis', 'Throwing up'] },
        { pt_code: '10012735', pt_name: 'Diarrhoea', soc: 'Gastrointestinal disorders', hlgt: 'Gastrointestinal motility and defaecation conditions', hlt: 'Diarrhoea (excl infective)', llts: ['Diarrhoea', 'Diarrhea', 'Loose stools'] },
        { pt_code: '10037844', pt_name: 'Rash', soc: 'Skin and subcutaneous tissue disorders', hlgt: 'Rashes, eruptions and exanthems', hlt: 'Rashes, eruptions and exanthems NEC', llts: ['Rash', 'Skin rash', 'Exanthema'] },
        { pt_code: '10020772', pt_name: 'Hyponatraemia', soc: 'Metabolism and nutrition disorders', hlgt: 'Electrolyte and fluid balance conditions', hlt: 'Sodium imbalance', llts: ['Hyponatraemia', 'Hyponatremia', 'Low blood sodium'] },
        { pt_code: '10039020', pt_name: 'Rhabdomyolysis', soc: 'Musculoskeletal disorders', hlgt: 'Muscle disorders', hlt: 'Muscle necrosis conditions', llts: ['Rhabdomyolysis', 'Muscle breakdown'] },
        { pt_code: '10002199', pt_name: 'Anaphylaxis', soc: 'Immune system disorders', hlgt: 'Allergic conditions', hlt: 'Anaphylactic and anaphylactoid responses', llts: ['Anaphylaxis', 'Anaphylactic reaction', 'Anaphylactic shock'] },
      ].filter(t => t.pt_name.toLowerCase().includes(query.toLowerCase()) || t.llts.some(l => l.toLowerCase().includes(query.toLowerCase())));
      setResults(mockResults);
    }
    setLoading(false);
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">MedDRA Browser</h2>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2">
          <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
            <h3 className="text-lg font-semibold text-gray-800 mb-4">Search MedDRA Terms</h3>
            <div className="flex gap-3">
              <input type="text" value={query} onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                className="flex-1 px-3 py-2 border rounded-lg" placeholder="Search by PT, LLT, or description..." />
              <button onClick={handleSearch} disabled={loading || !query.trim()}
                className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
                {loading ? 'Searching...' : 'Search'}
              </button>
            </div>
          </div>

          {results.length > 0 && (
            <div className="bg-white rounded-xl shadow-sm border overflow-hidden mb-6">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 text-gray-600">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium">PT Code</th>
                    <th className="px-4 py-3 text-left font-medium">Preferred Term</th>
                    <th className="px-4 py-3 text-left font-medium">SOC</th>
                    <th className="px-4 py-3 text-left font-medium">LLTs</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {results.map((term) => (
                    <tr key={term.pt_code} className="hover:bg-gray-50 cursor-pointer"
                      onClick={() => setSelectedTerm(term)}>
                      <td className="px-4 py-3 font-mono text-xs text-gray-500">{term.pt_code}</td>
                      <td className="px-4 py-3 font-medium text-pv-600">{term.pt_name}</td>
                      <td className="px-4 py-3 text-xs text-gray-500">{term.soc}</td>
                      <td className="px-4 py-3 text-xs text-gray-400">{term.llts.length} terms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {selectedTerm && (
            <div className="bg-white rounded-xl shadow-sm border p-6">
              <h3 className="text-lg font-semibold text-gray-800 mb-4">Term Hierarchy</h3>
              <div className="space-y-3">
                <div className="flex items-center">
                  <span className="w-20 text-xs font-medium text-gray-500">SOC</span>
                  <span className="px-3 py-1 bg-red-50 text-red-700 rounded text-sm">{selectedTerm.soc}</span>
                </div>
                <div className="flex items-center">
                  <span className="w-20 text-xs font-medium text-gray-500">HLGT</span>
                  <div className="border-l-2 border-gray-300 pl-4">
                    <span className="px-3 py-1 bg-orange-50 text-orange-700 rounded text-sm">{selectedTerm.hlgt}</span>
                  </div>
                </div>
                <div className="flex items-center">
                  <span className="w-20 text-xs font-medium text-gray-500">HLT</span>
                  <div className="border-l-2 border-gray-300 pl-8">
                    <span className="px-3 py-1 bg-yellow-50 text-yellow-700 rounded text-sm">{selectedTerm.hlt}</span>
                  </div>
                </div>
                <div className="flex items-center">
                  <span className="w-20 text-xs font-medium text-gray-500">PT</span>
                  <div className="border-l-2 border-gray-300 pl-12">
                    <span className="px-3 py-1 bg-green-50 text-green-700 rounded text-sm font-medium">{selectedTerm.pt_name}</span>
                    <span className="ml-2 text-xs text-gray-400">({selectedTerm.pt_code})</span>
                  </div>
                </div>
                <div className="flex items-start">
                  <span className="w-20 text-xs font-medium text-gray-500 mt-1">LLTs</span>
                  <div className="border-l-2 border-gray-300 pl-16">
                    <div className="flex flex-wrap gap-2">
                      {selectedTerm.llts.map((llt, idx) => (
                        <span key={idx} className="px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-xs">{llt}</span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="col-span-1">
          <div className="bg-white rounded-xl shadow-sm border p-6">
            <h3 className="text-lg font-semibold text-gray-800 mb-4">Browse Hierarchy</h3>
            <div className="flex gap-1 mb-4">
              {(['soc', 'hlgt', 'hlt', 'pt'] as const).map((level) => (
                <button key={level} onClick={() => setBrowseLevel(level)}
                  className={`px-3 py-1 rounded text-xs font-medium uppercase ${
                    browseLevel === level ? 'bg-pv-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                  }`}>{level}</button>
              ))}
            </div>
            <div className="space-y-1 max-h-96 overflow-y-auto">
              {browseLevel === 'soc' && Object.keys(socHierarchy).map((soc) => (
                <div key={soc} className="p-2 hover:bg-gray-50 rounded cursor-pointer text-sm text-gray-700 border-l-3 border-red-300 pl-3">
                  {soc}
                  <span className="text-xs text-gray-400 ml-1">({socHierarchy[soc].length})</span>
                </div>
              ))}
              {browseLevel === 'hlgt' && Object.values(socHierarchy).flat().map((hlgt) => (
                <div key={hlgt} className="p-2 hover:bg-gray-50 rounded cursor-pointer text-sm text-gray-700 border-l-3 border-orange-300 pl-3">
                  {hlgt}
                </div>
              ))}
              {browseLevel !== 'soc' && browseLevel !== 'hlgt' && (
                <div className="text-sm text-gray-400 p-4 text-center">
                  Search for specific terms above to browse {browseLevel.toUpperCase()} level.
                </div>
              )}
            </div>
          </div>

          <div className="bg-white rounded-xl shadow-sm border p-6 mt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">MedDRA Hierarchy Guide</h3>
            <div className="space-y-2 text-xs text-gray-500">
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded bg-red-300 flex-shrink-0" />
                <span><strong>SOC</strong> - System Organ Class (highest)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded bg-orange-300 flex-shrink-0" />
                <span><strong>HLGT</strong> - High Level Group Term</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded bg-yellow-300 flex-shrink-0" />
                <span><strong>HLT</strong> - High Level Term</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded bg-green-300 flex-shrink-0" />
                <span><strong>PT</strong> - Preferred Term (reporting level)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded bg-blue-300 flex-shrink-0" />
                <span><strong>LLT</strong> - Lowest Level Term (entry level)</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
