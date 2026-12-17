import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createCase } from '../api';
import { CASE_TYPES } from '../types';

const JURISDICTIONS = ['AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA','HI','ID','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI','SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY'];

export default function CaseIntake() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    case_number: '', title: '', case_type: 'contract', plaintiff: '', defendant: '',
    court: '', judge: '', jurisdiction_state: '', jurisdiction_federal: false,
    fact_summary: '', claim_types: '' as string, key_issues: '' as string,
    claimed_damages: 0, business_unit: '', outside_counsel: '', lead_attorney: '',
    filing_date: '', trial_date: '', notes: '',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const payload = {
        ...form,
        claim_types: form.claim_types.split(',').map(s => s.trim()).filter(Boolean),
        key_issues: form.key_issues.split(',').map(s => s.trim()).filter(Boolean),
        filing_date: form.filing_date || null,
        trial_date: form.trial_date || null,
      };
      const created = await createCase(payload);
      navigate(`/cases/${created.id}/risk`);
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to create case');
    } finally {
      setLoading(false);
    }
  };

  const update = (field: string, value: any) => setForm(prev => ({ ...prev, [field]: value }));

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">New Case Intake</h1>
      <form onSubmit={handleSubmit} className="bg-white rounded-xl shadow p-6 space-y-6 max-w-4xl">
        {error && <div className="bg-red-50 text-red-700 p-3 rounded-lg text-sm">{error}</div>}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Case Number *</label>
            <input type="text" required value={form.case_number} onChange={e => update('case_number', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500" placeholder="LIT-2024-0001" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Case Type *</label>
            <select value={form.case_type} onChange={e => update('case_type', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500">
              {CASE_TYPES.map(t => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Case Title *</label>
          <input type="text" required value={form.title} onChange={e => update('title', e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500" placeholder="Smith v. Acme Corp" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Plaintiff *</label>
            <input type="text" required value={form.plaintiff} onChange={e => update('plaintiff', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Defendant *</label>
            <input type="text" required value={form.defendant} onChange={e => update('defendant', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Court</label>
            <input type="text" value={form.court} onChange={e => update('court', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" placeholder="S.D.N.Y." />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Judge</label>
            <input type="text" value={form.judge} onChange={e => update('judge', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Jurisdiction</label>
            <select value={form.jurisdiction_state} onChange={e => update('jurisdiction_state', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg">
              <option value="">Select state...</option>
              {JURISDICTIONS.map(j => <option key={j} value={j}>{j}</option>)}
            </select>
          </div>
        </div>

        <div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.jurisdiction_federal} onChange={e => update('jurisdiction_federal', e.target.checked)}
              className="rounded border-gray-300" />
            <span className="font-medium text-gray-700">Federal Court</span>
          </label>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Fact Summary *</label>
          <textarea required rows={5} value={form.fact_summary} onChange={e => update('fact_summary', e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
            placeholder="Describe the key facts of the case..." />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Claim Types (comma-separated)</label>
            <input type="text" value={form.claim_types} onChange={e => update('claim_types', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" placeholder="Title_VII, hostile_work_environment" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Key Issues (comma-separated)</label>
            <input type="text" value={form.key_issues} onChange={e => update('key_issues', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" placeholder="class certification, damages quantum" />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Claimed Damages ($)</label>
            <input type="number" value={form.claimed_damages} onChange={e => update('claimed_damages', Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Business Unit</label>
            <input type="text" value={form.business_unit} onChange={e => update('business_unit', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Outside Counsel</label>
            <input type="text" value={form.outside_counsel} onChange={e => update('outside_counsel', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Filing Date</label>
            <input type="date" value={form.filing_date} onChange={e => update('filing_date', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Trial Date</label>
            <input type="date" value={form.trial_date} onChange={e => update('trial_date', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
          <textarea rows={3} value={form.notes} onChange={e => update('notes', e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg" />
        </div>

        <div className="flex gap-3">
          <button type="submit" disabled={loading}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 font-medium">
            {loading ? 'Creating...' : 'Create Case & Assess Risk'}
          </button>
          <button type="button" onClick={() => navigate('/portfolio')}
            className="px-6 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 font-medium">
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
