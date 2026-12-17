import { useState } from 'react';

interface CompCheck { id: number; type: string; code1: string; code2: string; result: 'pass' | 'fail' | 'warning'; description: string; }

const SAMPLE_CHECKS: CompCheck[] = [
  { id: 1, type: 'NCCI PTP', code1: '45385', code2: '45378', result: 'fail', description: 'Diagnostic colonoscopy (45378) is bundled with polypectomy (45385). Cannot be reported separately.' },
  { id: 2, type: 'NCCI PTP', code1: '45385', code2: '45380', result: 'warning', description: 'Biopsy (45380) with polypectomy (45385): modifier 59 may apply if performed at different site.' },
  { id: 3, type: 'NCCI MUE', code1: '99214', code2: '', result: 'pass', description: 'Units within MUE limit (1 per day).' },
  { id: 4, type: 'LCD/NCD', code1: '27447', code2: 'M17.11', result: 'pass', description: 'Medical necessity met: M17.11 (Primary OA right knee) supports TKA (27447) per LCD L33757.' },
  { id: 5, type: 'LCD/NCD', code1: '93458', code2: 'R07.9', result: 'pass', description: 'Medical necessity met: R07.9 (Chest pain) supports cardiac catheterization per LCD L35064.' },
  { id: 6, type: 'Modifier', code1: '27447', code2: 'LT', result: 'pass', description: 'Modifier LT is appropriate for TKA (27447).' },
  { id: 7, type: 'Age/Sex', code1: '27447', code2: '', result: 'pass', description: 'Age and sex appropriate for total knee arthroplasty.' },
  { id: 8, type: 'Global Period', code1: '27447', code2: '27130', result: 'warning', description: 'Both 27447 and 27130 have 90-day global periods. Verify not within each other global period.' },
];

export default function CompliancePanel() {
  const [checks] = useState(SAMPLE_CHECKS);
  const [filterResult, setFilterResult] = useState<string>('');

  const filtered = checks.filter((c) => !filterResult || c.result === filterResult);
  const counts = { pass: checks.filter((c) => c.result === 'pass').length, fail: checks.filter((c) => c.result === 'fail').length, warning: checks.filter((c) => c.result === 'warning').length };

  return (
    <div className="space-y-4">
      {/* Summary cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-success-50 rounded-xl border border-green-200 p-4 text-center cursor-pointer" onClick={() => setFilterResult(filterResult === 'pass' ? '' : 'pass')}>
          <div className="text-2xl font-bold text-success-700">{counts.pass}</div>
          <div className="text-sm text-success-700">Passed</div>
        </div>
        <div className="bg-warning-50 rounded-xl border border-yellow-200 p-4 text-center cursor-pointer" onClick={() => setFilterResult(filterResult === 'warning' ? '' : 'warning')}>
          <div className="text-2xl font-bold text-warning-700">{counts.warning}</div>
          <div className="text-sm text-warning-700">Warnings</div>
        </div>
        <div className="bg-danger-50 rounded-xl border border-red-200 p-4 text-center cursor-pointer" onClick={() => setFilterResult(filterResult === 'fail' ? '' : 'fail')}>
          <div className="text-2xl font-bold text-danger-700">{counts.fail}</div>
          <div className="text-sm text-danger-700">Failed</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200 flex justify-between items-center">
          <h2 className="font-semibold text-gray-800">Compliance Check Results</h2>
          {filterResult && <button onClick={() => setFilterResult('')} className="text-xs text-primary-600">Clear filter</button>}
        </div>
        <div className="divide-y divide-gray-100">
          {filtered.map((check) => (
            <div key={check.id} className="px-6 py-4">
              <div className="flex items-center gap-3">
                <span className={`w-2 h-2 rounded-full ${check.result === 'pass' ? 'bg-success-500' : check.result === 'fail' ? 'bg-danger-500' : 'bg-warning-500'}`} />
                <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">{check.type}</span>
                <span className="text-sm font-mono text-gray-700">{check.code1}{check.code2 ? ` / ${check.code2}` : ''}</span>
                <span className={`text-xs font-bold uppercase ${check.result === 'pass' ? 'text-success-700' : check.result === 'fail' ? 'text-danger-700' : 'text-warning-700'}`}>
                  {check.result}
                </span>
              </div>
              <p className="mt-1 text-sm text-gray-600 ml-5">{check.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
