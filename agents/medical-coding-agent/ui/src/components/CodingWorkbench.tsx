import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useEncounters } from '../hooks/useEncounters';
import { useCoding } from '../hooks/useCoding';
import type { CodingResponse, Encounter } from '../types';

export default function CodingWorkbench() {
  const { encounterId } = useParams<{ encounterId: string }>();
  const { getEncounter } = useEncounters();
  const { autoCode, loading: codingLoading } = useCoding();
  const [encounter, setEncounter] = useState<Encounter | null>(null);
  const [codingResult, setCodingResult] = useState<CodingResponse | null>(null);
  const [activeTab, setActiveTab] = useState<'diagnoses' | 'procedures' | 'drg' | 'compliance'>('diagnoses');
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (encounterId) {
      getEncounter(encounterId).then(setEncounter).catch(() => setLoadError('Encounter not found'));
    }
  }, [encounterId, getEncounter]);

  const handleAutoCode = async () => {
    if (!encounterId) return;
    try {
      const result = await autoCode(encounterId, true);
      setCodingResult(result);
      // Refresh encounter to get updated status
      const updated = await getEncounter(encounterId);
      setEncounter(updated);
    } catch {
      setLoadError('Auto-coding failed');
    }
  };

  if (!encounterId) {
    return (
      <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
        <svg className="mx-auto h-16 w-16 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
        </svg>
        <h2 className="mt-4 text-xl font-semibold text-gray-700">Coding Workbench</h2>
        <p className="mt-2 text-gray-500">Select an encounter from the Encounters page to begin coding.</p>
      </div>
    );
  }

  if (loadError) return <div className="bg-danger-50 text-danger-700 p-4 rounded-lg">{loadError}</div>;
  if (!encounter) return <div className="p-8 text-center text-gray-500">Loading encounter...</div>;

  const tabs = ['diagnoses', 'procedures', 'drg', 'compliance'] as const;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Left: Document viewer */}
      <div className="lg:col-span-1 space-y-4">
        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-gray-800">Clinical Document</h3>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
              encounter.status === 'coded' ? 'bg-primary-50 text-primary-700' :
              encounter.status === 'approved' ? 'bg-success-50 text-success-700' :
              'bg-gray-100 text-gray-600'
            }`}>{encounter.status}</span>
          </div>
          <div className="text-xs text-gray-500 space-y-1 mb-3">
            <div>Patient: <span className="font-medium text-gray-700">{encounter.patient_name}</span> ({encounter.patient_mrn})</div>
            <div>Encounter: {encounter.encounter_number} | Type: <span className="capitalize">{encounter.encounter_type}</span></div>
            <div>Physician: {encounter.attending_physician}</div>
            <div>Date: {new Date(encounter.service_date).toLocaleDateString()}</div>
          </div>
          <pre className="bg-gray-50 p-3 rounded-lg text-xs font-mono text-gray-700 max-h-96 overflow-y-auto whitespace-pre-wrap">
            {encounter.clinical_text}
          </pre>
        </div>

        <button onClick={handleAutoCode} disabled={codingLoading}
          className="w-full py-3 bg-primary-600 text-white rounded-xl hover:bg-primary-700 disabled:opacity-50 font-medium transition-colors flex items-center justify-center gap-2">
          {codingLoading ? (
            <><svg className="animate-spin h-4 w-4" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" /><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" /></svg> Coding...</>
          ) : 'Run AI Auto-Code'}
        </button>

        {encounter.ai_confidence != null && (
          <div className="bg-white rounded-xl border border-gray-200 p-4 text-sm">
            <div className="flex justify-between"><span className="text-gray-600">AI Confidence</span><span className="font-semibold">{(encounter.ai_confidence * 100).toFixed(1)}%</span></div>
            <div className="mt-1 w-full bg-gray-200 rounded-full h-2">
              <div className="bg-primary-600 h-2 rounded-full" style={{ width: `${encounter.ai_confidence * 100}%` }} />
            </div>
            {encounter.drg_code && <div className="mt-3 flex justify-between"><span className="text-gray-600">DRG</span><span className="font-mono font-semibold">{encounter.drg_code}</span></div>}
            {encounter.estimated_reimbursement != null && <div className="mt-1 flex justify-between"><span className="text-gray-600">Est. Reimbursement</span><span className="font-semibold text-success-700">${encounter.estimated_reimbursement.toLocaleString()}</span></div>}
          </div>
        )}
      </div>

      {/* Right: Code suggestions */}
      <div className="lg:col-span-2 space-y-4">
        {/* Tabs */}
        <div className="bg-white rounded-xl border border-gray-200">
          <div className="border-b border-gray-200 px-4">
            <nav className="flex gap-4">
              {tabs.map((tab) => (
                <button key={tab} onClick={() => setActiveTab(tab)}
                  className={`py-3 px-2 text-sm font-medium border-b-2 transition-colors capitalize ${
                    activeTab === tab ? 'border-primary-600 text-primary-700' : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}>{tab}</button>
              ))}
            </nav>
          </div>

          <div className="p-4">
            {activeTab === 'diagnoses' && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-gray-700 mb-3">Assigned Diagnosis Codes</h4>
                {encounter.codes.filter((c) => c.code_type === 'ICD-10-CM').length === 0 && !codingResult ? (
                  <p className="text-gray-500 text-sm">No diagnoses assigned yet. Click "Run AI Auto-Code" to begin.</p>
                ) : (
                  (codingResult?.diagnoses ?? encounter.codes.filter((c) => c.code_type === 'ICD-10-CM')).map((item, i) => (
                    <div key={i} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                      <span className={`text-xs px-1.5 py-0.5 rounded font-mono font-bold ${i === 0 ? 'bg-primary-100 text-primary-800' : 'bg-gray-200 text-gray-700'}`}>
                        {'code' in item ? item.code : ''}
                      </span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-800">{'description' in item ? item.description : ''}</p>
                        <div className="flex items-center gap-2 mt-1">
                          <span className="text-xs text-gray-500">{i === 0 ? 'Principal' : 'Secondary'}</span>
                          {'confidence' in item && <span className="text-xs text-gray-400">{((item.confidence as number) * 100).toFixed(0)}% confidence</span>}
                          {'poa_indicator' in item && item.poa_indicator && <span className="text-xs bg-blue-50 text-blue-700 px-1 rounded">POA: {item.poa_indicator}</span>}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === 'procedures' && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-gray-700 mb-3">Assigned Procedure Codes</h4>
                {encounter.codes.filter((c) => ['CPT', 'HCPCS'].includes(c.code_type)).length === 0 && !codingResult ? (
                  <p className="text-gray-500 text-sm">No procedures assigned yet.</p>
                ) : (
                  (codingResult?.procedures ?? encounter.codes.filter((c) => ['CPT', 'HCPCS'].includes(c.code_type))).map((item, i) => (
                    <div key={i} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                      <span className="text-xs px-1.5 py-0.5 rounded font-mono font-bold bg-green-100 text-green-800">
                        {'code' in item ? item.code : ''}
                      </span>
                      <div className="flex-1">
                        <p className="text-sm font-medium text-gray-800">{'description' in item ? item.description : ''}</p>
                        <div className="flex items-center gap-2 mt-1">
                          <span className="text-xs text-gray-500">{'code_type' in item ? item.code_type : 'CPT'}</span>
                          {'modifiers' in item && (item.modifiers as string[])?.length > 0 && (
                            <span className="text-xs bg-yellow-50 text-yellow-700 px-1 rounded">Mod: {(item.modifiers as string[]).join(', ')}</span>
                          )}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === 'drg' && (
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-3">DRG Assignment</h4>
                {codingResult?.drg ? (
                  <div className="bg-gray-50 rounded-lg p-4 space-y-2">
                    <div className="flex justify-between"><span className="text-sm text-gray-600">DRG Code</span><span className="font-mono font-bold text-lg">{codingResult.drg.drg_code}</span></div>
                    <div className="text-sm text-gray-700">{codingResult.drg.description}</div>
                    <div className="grid grid-cols-2 gap-4 mt-3">
                      <div><span className="text-xs text-gray-500">MDC</span><div className="font-medium">{codingResult.drg.mdc}</div></div>
                      <div><span className="text-xs text-gray-500">Relative Weight</span><div className="font-medium">{codingResult.drg.relative_weight.toFixed(4)}</div></div>
                      <div><span className="text-xs text-gray-500">GMLOS</span><div className="font-medium">{codingResult.drg.geometric_mean_los} days</div></div>
                      <div><span className="text-xs text-gray-500">CC/MCC Tier</span><div className="font-medium">{codingResult.drg.cc_mcc_tier}</div></div>
                    </div>
                  </div>
                ) : encounter.drg_code ? (
                  <div className="bg-gray-50 rounded-lg p-4">
                    <div className="text-lg font-mono font-bold">{encounter.drg_code}</div>
                    <div className="text-sm text-gray-600">{encounter.drg_description}</div>
                    <div className="text-sm mt-2">Weight: {encounter.drg_weight?.toFixed(4)}</div>
                  </div>
                ) : <p className="text-gray-500 text-sm">DRG not yet assigned. Run auto-code for an inpatient encounter.</p>}
              </div>
            )}

            {activeTab === 'compliance' && (
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-3">Compliance Checks</h4>
                {codingResult?.compliance_issues && codingResult.compliance_issues.length > 0 ? (
                  <div className="space-y-2">
                    {codingResult.compliance_issues.map((issue, i) => (
                      <div key={i} className={`p-3 rounded-lg border ${
                        issue.result === 'fail' ? 'bg-danger-50 border-danger-200' : 'bg-warning-50 border-warning-200'
                      }`}>
                        <div className="flex items-center gap-2">
                          <span className={`text-xs font-bold uppercase ${issue.result === 'fail' ? 'text-danger-700' : 'text-warning-700'}`}>{issue.result}</span>
                          <span className="text-xs text-gray-500">{issue.check_type}</span>
                        </div>
                        <p className="text-sm text-gray-700 mt-1">{issue.description}</p>
                        <div className="text-xs text-gray-500 mt-1">Codes: {issue.code1}{issue.code2 ? ` / ${issue.code2}` : ''}</div>
                      </div>
                    ))}
                  </div>
                ) : <p className="text-success-700 text-sm">No compliance issues found.</p>}
              </div>
            )}
          </div>
        </div>

        {codingResult && (
          <div className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between text-sm">
            <span className="text-gray-500">Processing time: {codingResult.processing_time_ms}ms</span>
            <span className="text-gray-500">Overall confidence: <span className="font-semibold">{(codingResult.overall_confidence * 100).toFixed(1)}%</span></span>
          </div>
        )}
      </div>
    </div>
  );
}
