import React, { useState } from 'react';

const STEPS = ['Personal Info', 'Household', 'Income', 'Expenses', 'Programs', 'Review'];

const PROGRAMS = [
  { value: 'SNAP', label: 'SNAP (Food Stamps)', desc: 'Supplemental Nutrition Assistance' },
  { value: 'Medicaid', label: 'Medicaid', desc: 'Health coverage' },
  { value: 'TANF', label: 'TANF', desc: 'Temporary cash assistance' },
  { value: 'Housing', label: 'Housing (Section 8)', desc: 'Housing Choice Voucher' },
  { value: 'LIHEAP', label: 'LIHEAP', desc: 'Energy assistance' },
  { value: 'WIC', label: 'WIC', desc: 'Women, Infants, Children nutrition' },
];

export default function ApplicationWizard() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    first_name: '', last_name: '', date_of_birth: '', ssn_last_four: '',
    email: '', phone: '', address_line1: '', city: '', state: '', zip_code: '',
    citizenship_status: 'us_citizen', is_disabled: false, is_elderly: false,
    is_pregnant: false, is_veteran: false, primary_language: 'English',
    household_members: [] as Record<string, unknown>[],
    income_records: [] as Record<string, unknown>[],
    programs_requested: [] as string[],
    shelter_costs_monthly: 0, dependent_care_costs_monthly: 0,
    medical_costs_monthly: 0, child_support_paid_monthly: 0, resources_total: 0,
  });

  const updateField = (field: string, value: unknown) =>
    setForm((prev) => ({ ...prev, [field]: value }));

  const toggleProgram = (prog: string) =>
    setForm((prev) => ({
      ...prev,
      programs_requested: prev.programs_requested.includes(prog)
        ? prev.programs_requested.filter((p) => p !== prog)
        : [...prev.programs_requested, prog],
    }));

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">New Application</h2>

      {/* Step indicator */}
      <div className="flex items-center gap-2 mb-8">
        {STEPS.map((s, i) => (
          <React.Fragment key={s}>
            <button
              onClick={() => setStep(i)}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                i === step
                  ? 'bg-primary-500 text-white'
                  : i < step
                  ? 'bg-green-100 text-green-800'
                  : 'bg-gray-100 text-gray-500'
              }`}
            >
              <span className="w-6 h-6 flex items-center justify-center rounded-full bg-white/20 text-xs">
                {i < step ? '\u2713' : i + 1}
              </span>
              {s}
            </button>
            {i < STEPS.length - 1 && <div className="flex-1 h-px bg-gray-200" />}
          </React.Fragment>
        ))}
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        {step === 0 && (
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">First Name *</label>
              <input className="w-full border rounded px-3 py-2" value={form.first_name} onChange={(e) => updateField('first_name', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Last Name *</label>
              <input className="w-full border rounded px-3 py-2" value={form.last_name} onChange={(e) => updateField('last_name', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Date of Birth *</label>
              <input type="date" className="w-full border rounded px-3 py-2" value={form.date_of_birth} onChange={(e) => updateField('date_of_birth', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">SSN (last 4)</label>
              <input maxLength={4} className="w-full border rounded px-3 py-2" value={form.ssn_last_four} onChange={(e) => updateField('ssn_last_four', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Email</label>
              <input type="email" className="w-full border rounded px-3 py-2" value={form.email} onChange={(e) => updateField('email', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Phone</label>
              <input className="w-full border rounded px-3 py-2" value={form.phone} onChange={(e) => updateField('phone', e.target.value)} />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium mb-1">Address</label>
              <input className="w-full border rounded px-3 py-2" value={form.address_line1} onChange={(e) => updateField('address_line1', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">City</label>
              <input className="w-full border rounded px-3 py-2" value={form.city} onChange={(e) => updateField('city', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">State</label>
              <input maxLength={2} className="w-full border rounded px-3 py-2" value={form.state} onChange={(e) => updateField('state', e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Citizenship Status</label>
              <select className="w-full border rounded px-3 py-2" value={form.citizenship_status} onChange={(e) => updateField('citizenship_status', e.target.value)}>
                <option value="us_citizen">US Citizen</option>
                <option value="lpr">Lawful Permanent Resident</option>
                <option value="qualified_alien">Qualified Alien</option>
                <option value="refugee">Refugee</option>
                <option value="asylee">Asylee</option>
                <option value="prucol">PRUCOL</option>
                <option value="undocumented">Undocumented</option>
              </select>
            </div>
            <div className="col-span-2 flex gap-6">
              {(['is_disabled', 'is_elderly', 'is_pregnant', 'is_veteran'] as const).map((f) => (
                <label key={f} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={form[f]} onChange={(e) => updateField(f, e.target.checked)} />
                  {f.replace('is_', '').charAt(0).toUpperCase() + f.replace('is_', '').slice(1)}
                </label>
              ))}
            </div>
          </div>
        )}

        {step === 1 && (
          <div>
            <p className="text-gray-600 mb-4">Add household members who live with the applicant.</p>
            {form.household_members.length === 0 && (
              <p className="text-gray-400 italic">No household members added yet.</p>
            )}
            {form.household_members.map((m, i) => (
              <div key={i} className="border rounded p-3 mb-2 flex justify-between items-center">
                <span>{m.first_name as string} {m.last_name as string} ({m.relationship as string})</span>
                <button className="text-red-500 text-sm" onClick={() => updateField('household_members', form.household_members.filter((_, j) => j !== i))}>Remove</button>
              </div>
            ))}
            <button className="mt-4 px-4 py-2 bg-primary-500 text-white rounded hover:bg-primary-600" onClick={() => {
              const name = prompt('First name?');
              if (name) {
                updateField('household_members', [
                  ...form.household_members,
                  { first_name: name, last_name: prompt('Last name?') || '', date_of_birth: prompt('DOB (YYYY-MM-DD)?') || '2000-01-01', relationship: prompt('Relationship (spouse/child/parent/sibling)?') || 'child' },
                ]);
              }
            }}>
              + Add Member
            </button>
          </div>
        )}

        {step === 2 && (
          <div>
            <p className="text-gray-600 mb-4">Add all household income sources.</p>
            {form.income_records.map((r, i) => (
              <div key={i} className="border rounded p-3 mb-2 flex justify-between">
                <span>{r.income_type as string}: ${(r.amount_monthly as number).toFixed(2)}/mo</span>
                <button className="text-red-500 text-sm" onClick={() => updateField('income_records', form.income_records.filter((_, j) => j !== i))}>Remove</button>
              </div>
            ))}
            <button className="mt-4 px-4 py-2 bg-primary-500 text-white rounded hover:bg-primary-600" onClick={() => {
              const type = prompt('Income type (earned_wages/unearned_ssi/unearned_ssdi/unearned_unemployment)?');
              const amount = prompt('Monthly amount?');
              if (type && amount) {
                updateField('income_records', [...form.income_records, { income_type: type, amount_monthly: parseFloat(amount) }]);
              }
            }}>
              + Add Income Source
            </button>
          </div>
        )}

        {step === 3 && (
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Monthly Shelter Costs (rent/mortgage + utilities)</label>
              <input type="number" className="w-full border rounded px-3 py-2" value={form.shelter_costs_monthly} onChange={(e) => updateField('shelter_costs_monthly', +e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Monthly Dependent Care Costs</label>
              <input type="number" className="w-full border rounded px-3 py-2" value={form.dependent_care_costs_monthly} onChange={(e) => updateField('dependent_care_costs_monthly', +e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Monthly Medical Costs (elderly/disabled)</label>
              <input type="number" className="w-full border rounded px-3 py-2" value={form.medical_costs_monthly} onChange={(e) => updateField('medical_costs_monthly', +e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Monthly Child Support Paid</label>
              <input type="number" className="w-full border rounded px-3 py-2" value={form.child_support_paid_monthly} onChange={(e) => updateField('child_support_paid_monthly', +e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Total Resources/Assets</label>
              <input type="number" className="w-full border rounded px-3 py-2" value={form.resources_total} onChange={(e) => updateField('resources_total', +e.target.value)} />
            </div>
          </div>
        )}

        {step === 4 && (
          <div>
            <p className="text-gray-600 mb-4">Select programs to apply for:</p>
            <div className="grid grid-cols-2 gap-3">
              {PROGRAMS.map((p) => (
                <label key={p.value} className={`flex items-start gap-3 p-4 border rounded-lg cursor-pointer transition-colors ${
                  form.programs_requested.includes(p.value) ? 'border-primary-500 bg-primary-50' : 'border-gray-200 hover:border-gray-300'
                }`}>
                  <input type="checkbox" checked={form.programs_requested.includes(p.value)} onChange={() => toggleProgram(p.value)} className="mt-1" />
                  <div>
                    <div className="font-medium">{p.label}</div>
                    <div className="text-sm text-gray-500">{p.desc}</div>
                  </div>
                </label>
              ))}
            </div>
          </div>
        )}

        {step === 5 && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Review Application</h3>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Applicant</span>
                <span className="font-medium">{form.first_name} {form.last_name}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Date of Birth</span>
                <span>{form.date_of_birth}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Household Size</span>
                <span>{1 + form.household_members.length}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Programs</span>
                <span>{form.programs_requested.join(', ') || 'None selected'}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Monthly Shelter</span>
                <span>${form.shelter_costs_monthly}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-gray-500">Resources</span>
                <span>${form.resources_total}</span>
              </div>
            </div>
            <button className="mt-6 px-6 py-3 bg-green-600 text-white rounded-lg font-medium hover:bg-green-700 w-full">
              Submit Application
            </button>
          </div>
        )}
      </div>

      {/* Navigation */}
      <div className="flex justify-between mt-6">
        <button disabled={step === 0} onClick={() => setStep(step - 1)} className="px-4 py-2 border rounded text-gray-600 disabled:opacity-30">
          Previous
        </button>
        <button disabled={step === STEPS.length - 1} onClick={() => setStep(step + 1)} className="px-4 py-2 bg-primary-500 text-white rounded disabled:opacity-30">
          Next
        </button>
      </div>
    </div>
  );
}
