import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useEncounters } from '../hooks/useEncounters';

const ENCOUNTER_TYPES = ['inpatient', 'outpatient', 'emergency', 'observation', 'ambulatory_surgery'];
const DOC_TYPES = ['progress_note', 'operative_report', 'discharge_summary', 'h_and_p', 'consultation'];

export default function EncounterUpload() {
  const navigate = useNavigate();
  const { encounters, loading, createEncounter } = useEncounters();
  const [dragActive, setDragActive] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({
    patient_mrn: '', patient_name: '', encounter_number: '', encounter_type: 'inpatient',
    service_date: new Date().toISOString().slice(0, 16), attending_physician: '',
    facility_npi: '1234567890', clinical_text: '', document_type: 'progress_note',
  });
  const [submitting, setSubmitting] = useState(false);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      const reader = new FileReader();
      reader.onload = () => {
        setForm((prev) => ({ ...prev, clinical_text: reader.result as string }));
        setFormOpen(true);
      };
      reader.readAsText(files[0]);
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const enc = await createEncounter({ ...form, service_date: new Date(form.service_date).toISOString() });
      navigate(`/coding/${enc.id}`);
    } catch {
      alert('Failed to create encounter');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Upload area */}
      <div
        className={`border-2 border-dashed rounded-xl p-12 text-center transition-colors ${
          dragActive ? 'border-primary-400 bg-primary-50' : 'border-gray-300 bg-white'
        }`}
        onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
      >
        <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
        </svg>
        <p className="mt-4 text-lg font-medium text-gray-700">Drop clinical documents here</p>
        <p className="mt-1 text-sm text-gray-500">Supports .txt, .pdf, .docx files</p>
        <button
          onClick={() => setFormOpen(true)}
          className="mt-4 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors text-sm"
        >
          Or enter manually
        </button>
      </div>

      {/* Manual entry form */}
      {formOpen && (
        <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <h2 className="text-lg font-semibold text-gray-800">New Encounter</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Patient MRN</label>
              <input type="text" required value={form.patient_mrn} onChange={(e) => setForm({ ...form, patient_mrn: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Patient Name</label>
              <input type="text" required value={form.patient_name} onChange={(e) => setForm({ ...form, patient_name: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Encounter #</label>
              <input type="text" required value={form.encounter_number} onChange={(e) => setForm({ ...form, encounter_number: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Encounter Type</label>
              <select value={form.encounter_type} onChange={(e) => setForm({ ...form, encounter_type: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500">
                {ENCOUNTER_TYPES.map((t) => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Service Date</label>
              <input type="datetime-local" required value={form.service_date} onChange={(e) => setForm({ ...form, service_date: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Attending Physician</label>
              <input type="text" required value={form.attending_physician} onChange={(e) => setForm({ ...form, attending_physician: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Document Type</label>
              <select value={form.document_type} onChange={(e) => setForm({ ...form, document_type: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500">
                {DOC_TYPES.map((t) => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Clinical Text</label>
            <textarea required rows={10} value={form.clinical_text} onChange={(e) => setForm({ ...form, clinical_text: e.target.value })}
              placeholder="Paste or type clinical documentation here..."
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-primary-500 focus:border-primary-500" />
          </div>
          <div className="flex gap-3">
            <button type="submit" disabled={submitting}
              className="px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 text-sm font-medium">
              {submitting ? 'Creating...' : 'Create & Code'}
            </button>
            <button type="button" onClick={() => setFormOpen(false)} className="px-4 py-2 border border-gray-300 rounded-lg text-sm text-gray-600 hover:bg-gray-50">
              Cancel
            </button>
          </div>
        </form>
      )}

      {/* Encounter list */}
      <div className="bg-white rounded-xl border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-800">Recent Encounters</h2>
          <span className="text-sm text-gray-500">{encounters.length} encounters</span>
        </div>
        {loading ? (
          <div className="p-8 text-center text-gray-500">Loading encounters...</div>
        ) : encounters.length === 0 ? (
          <div className="p-8 text-center text-gray-500">No encounters yet. Upload a clinical document to get started.</div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="text-left text-xs font-medium text-gray-500 uppercase border-b border-gray-100">
                <th className="px-6 py-3">Patient</th>
                <th className="px-6 py-3">Encounter</th>
                <th className="px-6 py-3">Type</th>
                <th className="px-6 py-3">Date</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Confidence</th>
                <th className="px-6 py-3">DRG</th>
                <th className="px-6 py-3">Codes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {encounters.map((enc) => (
                <tr key={enc.id} className="hover:bg-gray-50 cursor-pointer" onClick={() => navigate(`/coding/${enc.id}`)}>
                  <td className="px-6 py-3 text-sm">
                    <div className="font-medium text-gray-900">{enc.patient_name}</div>
                    <div className="text-gray-500 text-xs">{enc.patient_mrn}</div>
                  </td>
                  <td className="px-6 py-3 text-sm text-gray-600">{enc.encounter_number}</td>
                  <td className="px-6 py-3 text-sm capitalize text-gray-600">{enc.encounter_type}</td>
                  <td className="px-6 py-3 text-sm text-gray-600">{new Date(enc.service_date).toLocaleDateString()}</td>
                  <td className="px-6 py-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                      enc.status === 'approved' ? 'bg-success-50 text-success-700' :
                      enc.status === 'coded' ? 'bg-primary-50 text-primary-700' :
                      enc.status === 'rejected' ? 'bg-danger-50 text-danger-700' :
                      'bg-gray-100 text-gray-600'
                    }`}>{enc.status}</span>
                  </td>
                  <td className="px-6 py-3 text-sm text-gray-600">{enc.ai_confidence ? `${(enc.ai_confidence * 100).toFixed(0)}%` : '-'}</td>
                  <td className="px-6 py-3 text-sm font-mono text-gray-600">{enc.drg_code ?? '-'}</td>
                  <td className="px-6 py-3 text-sm text-gray-600">{enc.code_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
