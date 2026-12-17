import React, { useState, useEffect } from 'react';
import { casesApi } from '../api';
import { Case, Drug, AdverseEvent } from '../types';

export default function CaseIntake() {
  const [cases, setCases] = useState<Case[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [narrative, setNarrative] = useState('');
  const [reportType, setReportType] = useState('spontaneous');
  const [reporterQual, setReporterQual] = useState('physician');
  const [reporterCountry, setReporterCountry] = useState('US');
  const [drugs, setDrugs] = useState<Partial<Drug>[]>([{ drug_name: '', dose: '', route: 'oral', is_suspect: true }]);
  const [events, setEvents] = useState<Partial<AdverseEvent>[]>([{ description: '', outcome: 'unknown', seriousness: 'non_serious', is_serious: false }]);

  useEffect(() => { loadCases(); }, []);

  const loadCases = async () => {
    try {
      const res = await casesApi.list();
      setCases(res.data.cases || []);
    } catch { setCases([]); }
  };

  const addDrug = () => setDrugs([...drugs, { drug_name: '', dose: '', route: 'oral', is_suspect: true }]);
  const addEvent = () => setEvents([...events, { description: '', outcome: 'unknown', seriousness: 'non_serious', is_serious: false }]);

  const updateDrug = (idx: number, field: string, value: string | boolean) => {
    const updated = [...drugs];
    (updated[idx] as Record<string, unknown>)[field] = value;
    setDrugs(updated);
  };

  const updateEvent = (idx: number, field: string, value: string | boolean) => {
    const updated = [...events];
    (updated[idx] as Record<string, unknown>)[field] = value;
    setEvents(updated);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await casesApi.create({
        report_type: reportType, narrative,
        reporter_qualification: reporterQual, reporter_country: reporterCountry,
        drugs, events,
      });
      setShowForm(false);
      setNarrative('');
      setDrugs([{ drug_name: '', dose: '', route: 'oral', is_suspect: true }]);
      setEvents([{ description: '', outcome: 'unknown', seriousness: 'non_serious', is_serious: false }]);
      loadCases();
    } catch (err) { console.error(err); }
    setLoading(false);
  };

  const statusColors: Record<string, string> = {
    intake: 'bg-blue-100 text-blue-800', triage: 'bg-yellow-100 text-yellow-800',
    processing: 'bg-purple-100 text-purple-800', submitted: 'bg-green-100 text-green-800',
    closed: 'bg-gray-100 text-gray-800',
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold text-gray-800">ICSR Case Management</h2>
        <button onClick={() => setShowForm(!showForm)}
          className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 font-medium">
          {showForm ? 'Cancel' : '+ New Case'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="bg-white rounded-xl shadow-sm border p-6 mb-6 space-y-6">
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Report Type</label>
              <select value={reportType} onChange={(e) => setReportType(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg">
                <option value="spontaneous">Spontaneous</option>
                <option value="study">Study</option>
                <option value="literature">Literature</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Reporter Qualification</label>
              <select value={reporterQual} onChange={(e) => setReporterQual(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg">
                <option value="physician">Physician</option>
                <option value="pharmacist">Pharmacist</option>
                <option value="nurse">Nurse</option>
                <option value="consumer">Consumer</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Reporter Country</label>
              <input type="text" value={reporterCountry} onChange={(e) => setReporterCountry(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg" maxLength={3} />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Case Narrative</label>
            <textarea value={narrative} onChange={(e) => setNarrative(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg h-32" placeholder="Enter case narrative..." />
          </div>

          <div>
            <div className="flex justify-between items-center mb-2">
              <h3 className="text-sm font-semibold text-gray-700">Suspect Drugs</h3>
              <button type="button" onClick={addDrug} className="text-sm text-pv-600 hover:text-pv-700">+ Add Drug</button>
            </div>
            {drugs.map((drug, idx) => (
              <div key={idx} className="grid grid-cols-4 gap-2 mb-2">
                <input placeholder="Drug name" value={drug.drug_name || ''} onChange={(e) => updateDrug(idx, 'drug_name', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm" />
                <input placeholder="Dose (e.g. 50mg)" value={drug.dose || ''} onChange={(e) => updateDrug(idx, 'dose', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm" />
                <select value={drug.route || 'oral'} onChange={(e) => updateDrug(idx, 'route', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm">
                  <option value="oral">Oral</option>
                  <option value="intravenous">Intravenous</option>
                  <option value="intramuscular">Intramuscular</option>
                  <option value="subcutaneous">Subcutaneous</option>
                  <option value="topical">Topical</option>
                </select>
                <input placeholder="Indication" value={(drug as Record<string, unknown>).indication as string || ''}
                  onChange={(e) => updateDrug(idx, 'indication', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm" />
              </div>
            ))}
          </div>

          <div>
            <div className="flex justify-between items-center mb-2">
              <h3 className="text-sm font-semibold text-gray-700">Adverse Events</h3>
              <button type="button" onClick={addEvent} className="text-sm text-pv-600 hover:text-pv-700">+ Add Event</button>
            </div>
            {events.map((evt, idx) => (
              <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                <input placeholder="Event description" value={evt.description || ''} onChange={(e) => updateEvent(idx, 'description', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm" />
                <select value={evt.outcome || 'unknown'} onChange={(e) => updateEvent(idx, 'outcome', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm">
                  <option value="recovered">Recovered</option>
                  <option value="recovering">Recovering</option>
                  <option value="not_recovered">Not Recovered</option>
                  <option value="fatal">Fatal</option>
                  <option value="unknown">Unknown</option>
                </select>
                <select value={evt.seriousness || 'non_serious'} onChange={(e) => updateEvent(idx, 'seriousness', e.target.value)}
                  className="px-3 py-2 border rounded-lg text-sm">
                  <option value="non_serious">Non-Serious</option>
                  <option value="death">Death</option>
                  <option value="life_threatening">Life-Threatening</option>
                  <option value="hospitalization">Hospitalization</option>
                  <option value="disability">Disability</option>
                  <option value="medically_important">Medically Important</option>
                </select>
              </div>
            ))}
          </div>

          <button type="submit" disabled={loading}
            className="px-6 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
            {loading ? 'Submitting...' : 'Submit Case'}
          </button>
        </form>
      )}

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Case #</th>
              <th className="px-4 py-3 text-left font-medium">Status</th>
              <th className="px-4 py-3 text-left font-medium">Serious</th>
              <th className="px-4 py-3 text-left font-medium">Type</th>
              <th className="px-4 py-3 text-left font-medium">Quality</th>
              <th className="px-4 py-3 text-left font-medium">Deadline</th>
              <th className="px-4 py-3 text-left font-medium">Created</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {cases.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-gray-400">No cases found. Create your first case above.</td></tr>
            ) : cases.map((c) => (
              <tr key={c.id} className="hover:bg-gray-50 cursor-pointer">
                <td className="px-4 py-3 font-medium text-pv-600">{c.case_number}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[c.status] || 'bg-gray-100'}`}>
                    {c.status.replace('_', ' ')}
                  </span>
                </td>
                <td className="px-4 py-3">{c.is_serious ? <span className="text-red-600 font-medium">Yes</span> : 'No'}</td>
                <td className="px-4 py-3 capitalize">{c.report_type}</td>
                <td className="px-4 py-3">{c.quality_score ? `${(c.quality_score * 100).toFixed(0)}%` : '-'}</td>
                <td className="px-4 py-3 text-xs">{c.submission_deadline ? new Date(c.submission_deadline).toLocaleDateString() : '-'}</td>
                <td className="px-4 py-3 text-xs text-gray-500">{new Date(c.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
