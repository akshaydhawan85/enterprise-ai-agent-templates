import React, { useState, useEffect } from 'react';
import { reportsApi } from '../api';

interface Report {
  id: string;
  case_id: string;
  case_number: string;
  report_type: string;
  format: string;
  status: string;
  version: number;
  submitted_at: string | null;
  created_at: string;
  validation_errors: string[];
}

export default function RegulatoryReports() {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [showGenerate, setShowGenerate] = useState(false);
  const [genCaseId, setGenCaseId] = useState('');
  const [genFormat, setGenFormat] = useState('e2b_r3');
  const [genReportType, setGenReportType] = useState('initial');
  const [generating, setGenerating] = useState(false);
  const [xmlPreview, setXmlPreview] = useState<string | null>(null);
  const [nullifyId, setNullifyId] = useState<string | null>(null);
  const [nullifyReason, setNullifyReason] = useState('');

  useEffect(() => { loadReports(); }, []);

  const loadReports = async () => {
    setLoading(true);
    try {
      const res = await reportsApi.list();
      setReports(res.data.reports || []);
    } catch { setReports([]); }
    setLoading(false);
  };

  const handleGenerate = async () => {
    if (!genCaseId) return;
    setGenerating(true);
    try {
      await reportsApi.generate({
        case_id: genCaseId,
        format: genFormat,
        report_type: genReportType,
      });
      setShowGenerate(false);
      setGenCaseId('');
      loadReports();
    } catch (err) { console.error(err); }
    setGenerating(false);
  };

  const handleSubmit = async (reportId: string) => {
    try {
      await reportsApi.submit(reportId);
      loadReports();
    } catch (err) { console.error(err); }
  };

  const handleNullify = async () => {
    if (!nullifyId || !nullifyReason) return;
    try {
      await reportsApi.nullify(nullifyId, nullifyReason);
      setNullifyId(null);
      setNullifyReason('');
      loadReports();
    } catch (err) { console.error(err); }
  };

  const viewXml = async (reportId: string) => {
    try {
      const res = await reportsApi.getXml(reportId);
      setXmlPreview(res.data.xml || res.data);
    } catch (err) { console.error(err); }
  };

  const statusColors: Record<string, string> = {
    draft: 'bg-gray-100 text-gray-800',
    validated: 'bg-blue-100 text-blue-800',
    submitted: 'bg-green-100 text-green-800',
    accepted: 'bg-green-200 text-green-900',
    rejected: 'bg-red-100 text-red-800',
    nullified: 'bg-yellow-100 text-yellow-800',
  };

  const formatLabels: Record<string, string> = {
    e2b_r3: 'E2B(R3)',
    e2b_r2: 'E2B(R2)',
    cioms_i: 'CIOMS I',
    medwatch_3500a: 'MedWatch 3500A',
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold text-gray-800">Regulatory Reports</h2>
        <button onClick={() => setShowGenerate(!showGenerate)}
          className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 font-medium">
          {showGenerate ? 'Cancel' : '+ Generate Report'}
        </button>
      </div>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-gray-800">{reports.length}</div>
          <div className="text-sm text-gray-500">Total Reports</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-blue-600">{reports.filter(r => r.status === 'validated').length}</div>
          <div className="text-sm text-gray-500">Ready to Submit</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-green-600">{reports.filter(r => r.status === 'submitted').length}</div>
          <div className="text-sm text-gray-500">Submitted</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-red-600">{reports.filter(r => r.validation_errors?.length > 0).length}</div>
          <div className="text-sm text-gray-500">Validation Issues</div>
        </div>
      </div>

      {showGenerate && (
        <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Generate Regulatory Report</h3>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Case ID</label>
              <input type="text" value={genCaseId} onChange={(e) => setGenCaseId(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg" placeholder="Enter case ID" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Format</label>
              <select value={genFormat} onChange={(e) => setGenFormat(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg">
                <option value="e2b_r3">E2B(R3) - ICH ICSR</option>
                <option value="e2b_r2">E2B(R2) - Legacy</option>
                <option value="cioms_i">CIOMS I Form</option>
                <option value="medwatch_3500a">FDA MedWatch 3500A</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Report Type</label>
              <select value={genReportType} onChange={(e) => setGenReportType(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg">
                <option value="initial">Initial</option>
                <option value="followup">Follow-up</option>
                <option value="amendment">Amendment</option>
              </select>
            </div>
          </div>
          <div className="mt-4">
            <button onClick={handleGenerate} disabled={generating || !genCaseId}
              className="px-6 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
              {generating ? 'Generating...' : 'Generate'}
            </button>
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Case #</th>
              <th className="px-4 py-3 text-left font-medium">Format</th>
              <th className="px-4 py-3 text-left font-medium">Type</th>
              <th className="px-4 py-3 text-left font-medium">Version</th>
              <th className="px-4 py-3 text-left font-medium">Status</th>
              <th className="px-4 py-3 text-left font-medium">Created</th>
              <th className="px-4 py-3 text-left font-medium">Submitted</th>
              <th className="px-4 py-3 text-left font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={8} className="px-4 py-8 text-center text-gray-400">Loading reports...</td></tr>
            ) : reports.length === 0 ? (
              <tr><td colSpan={8} className="px-4 py-8 text-center text-gray-400">No reports generated yet.</td></tr>
            ) : reports.map((r) => (
              <tr key={r.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium text-pv-600">{r.case_number || r.case_id}</td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 bg-indigo-50 text-indigo-700 rounded text-xs font-medium">
                    {formatLabels[r.format] || r.format}
                  </span>
                </td>
                <td className="px-4 py-3 capitalize text-xs">{r.report_type}</td>
                <td className="px-4 py-3 text-xs">v{r.version}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[r.status] || 'bg-gray-100'}`}>
                    {r.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs text-gray-500">{new Date(r.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3 text-xs text-gray-500">{r.submitted_at ? new Date(r.submitted_at).toLocaleDateString() : '-'}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    <button onClick={() => viewXml(r.id)} className="text-xs text-blue-600 hover:text-blue-700">View</button>
                    {(r.status === 'draft' || r.status === 'validated') && (
                      <button onClick={() => handleSubmit(r.id)} className="text-xs text-green-600 hover:text-green-700">Submit</button>
                    )}
                    {r.status === 'submitted' && (
                      <button onClick={() => { setNullifyId(r.id); setNullifyReason(''); }}
                        className="text-xs text-red-600 hover:text-red-700">Nullify</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {xmlPreview && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-4xl max-h-[80vh] overflow-hidden flex flex-col">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">Report Preview</h3>
              <button onClick={() => setXmlPreview(null)} className="text-gray-400 hover:text-gray-600 text-xl">&times;</button>
            </div>
            <pre className="flex-1 overflow-auto bg-gray-900 text-green-400 p-4 rounded-lg text-xs font-mono whitespace-pre-wrap">
              {typeof xmlPreview === 'string' ? xmlPreview : JSON.stringify(xmlPreview, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {nullifyId && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-md">
            <h3 className="text-lg font-semibold mb-4">Nullify Report</h3>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Reason for Nullification</label>
              <textarea value={nullifyReason} onChange={(e) => setNullifyReason(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg h-24" placeholder="Provide reason..." />
            </div>
            <div className="flex gap-3 justify-end mt-4">
              <button onClick={() => setNullifyId(null)}
                className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300">Cancel</button>
              <button onClick={handleNullify} disabled={!nullifyReason}
                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50 font-medium">Nullify</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
