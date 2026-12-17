import { useState } from 'react';

interface CodeResult { code: string; description: string; type: string; category?: string; }

const ICD10_SAMPLE: CodeResult[] = [
  { code: 'I20.9', description: 'Angina pectoris, unspecified', type: 'ICD-10-CM', category: 'Circulatory' },
  { code: 'I50.9', description: 'Heart failure, unspecified', type: 'ICD-10-CM', category: 'Circulatory' },
  { code: 'I50.21', description: 'Acute systolic heart failure', type: 'ICD-10-CM', category: 'Circulatory' },
  { code: 'J18.9', description: 'Pneumonia, unspecified organism', type: 'ICD-10-CM', category: 'Respiratory' },
  { code: 'K35.80', description: 'Unspecified acute appendicitis', type: 'ICD-10-CM', category: 'Digestive' },
  { code: 'M17.11', description: 'Primary osteoarthritis, right knee', type: 'ICD-10-CM', category: 'Musculoskeletal' },
  { code: 'E11.65', description: 'Type 2 diabetes with hyperglycemia', type: 'ICD-10-CM', category: 'Endocrine' },
  { code: 'E11.9', description: 'Type 2 diabetes without complications', type: 'ICD-10-CM', category: 'Endocrine' },
  { code: 'A41.9', description: 'Sepsis, unspecified organism', type: 'ICD-10-CM', category: 'Infectious' },
  { code: 'R07.9', description: 'Chest pain, unspecified', type: 'ICD-10-CM', category: 'Symptoms' },
];

const CPT_SAMPLE: CodeResult[] = [
  { code: '99214', description: 'Office visit, established, moderate', type: 'CPT', category: 'E/M' },
  { code: '99223', description: 'Initial hospital care, high complexity', type: 'CPT', category: 'E/M' },
  { code: '27447', description: 'Total knee arthroplasty', type: 'CPT', category: 'Surgery' },
  { code: '44970', description: 'Laparoscopic appendectomy', type: 'CPT', category: 'Surgery' },
  { code: '45385', description: 'Colonoscopy with snare polypectomy', type: 'CPT', category: 'Surgery' },
  { code: '93000', description: 'Electrocardiogram, 12-lead', type: 'CPT', category: 'Medicine' },
  { code: '93306', description: 'Echocardiography, complete', type: 'CPT', category: 'Medicine' },
  { code: '71046', description: 'Chest X-ray, 2 views', type: 'CPT', category: 'Radiology' },
];

export default function CodeSearch() {
  const [query, setQuery] = useState('');
  const [codeSystem, setCodeSystem] = useState<'all' | 'icd10' | 'cpt'>('all');
  const allCodes = [...ICD10_SAMPLE, ...CPT_SAMPLE];

  const filtered = allCodes.filter((c) => {
    const matchesSystem = codeSystem === 'all' || (codeSystem === 'icd10' && c.type === 'ICD-10-CM') || (codeSystem === 'cpt' && c.type === 'CPT');
    const matchesQuery = !query || c.code.toLowerCase().includes(query.toLowerCase()) || c.description.toLowerCase().includes(query.toLowerCase());
    return matchesSystem && matchesQuery;
  });

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <div className="flex gap-4">
          <input type="text" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by code or description..." className="flex-1 px-4 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
          <select value={codeSystem} onChange={(e) => setCodeSystem(e.target.value as 'all' | 'icd10' | 'cpt')}
            className="px-4 py-2 border border-gray-300 rounded-lg text-sm">
            <option value="all">All Code Systems</option>
            <option value="icd10">ICD-10-CM</option>
            <option value="cpt">CPT/HCPCS</option>
          </select>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200">
        <div className="px-6 py-3 border-b border-gray-200 flex justify-between items-center">
          <h3 className="font-semibold text-gray-800">Results</h3>
          <span className="text-sm text-gray-500">{filtered.length} codes</span>
        </div>
        <div className="divide-y divide-gray-100">
          {filtered.map((c) => (
            <div key={c.code + c.type} className="px-6 py-3 hover:bg-gray-50 flex items-center gap-4">
              <span className={`font-mono text-sm font-bold px-2 py-1 rounded ${
                c.type === 'ICD-10-CM' ? 'bg-blue-50 text-blue-700' : 'bg-green-50 text-green-700'
              }`}>{c.code}</span>
              <div className="flex-1">
                <div className="text-sm font-medium text-gray-800">{c.description}</div>
                <div className="text-xs text-gray-500">{c.type} | {c.category}</div>
              </div>
              <button className="text-xs text-primary-600 hover:text-primary-800 font-medium">Add to encounter</button>
            </div>
          ))}
          {filtered.length === 0 && <div className="px-6 py-8 text-center text-gray-500 text-sm">No matching codes found</div>}
        </div>
      </div>
    </div>
  );
}
