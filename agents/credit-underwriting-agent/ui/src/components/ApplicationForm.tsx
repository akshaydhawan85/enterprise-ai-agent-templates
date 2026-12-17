import React, { useState } from "react";
import { api } from "../api/client";

interface Props {
  onComplete: (result: Record<string, unknown>) => void;
}

export default function ApplicationForm({ onComplete }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    legal_name: "",
    industry: "",
    sic_code: "",
    state: "",
    years_in_business: "",
    annual_revenue: "",
    number_of_employees: "",
    management_experience_years: "",
    guarantor_name: "",
    guarantor_net_worth: "",
    loan_type: "term_loan",
    requested_amount: "",
    proposed_rate: "",
    proposed_term_months: "",
    purpose: "",
    collateral_type: "",
    collateral_value: "",
  });

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const payload: Record<string, unknown> = {
        legal_name: form.legal_name,
        loan_type: form.loan_type,
        requested_amount: parseFloat(form.requested_amount),
        purpose: form.purpose,
      };

      if (form.industry) payload.industry = form.industry;
      if (form.sic_code) payload.sic_code = form.sic_code;
      if (form.state) payload.state = form.state;
      if (form.years_in_business) payload.years_in_business = parseInt(form.years_in_business);
      if (form.annual_revenue) payload.annual_revenue = parseFloat(form.annual_revenue);
      if (form.number_of_employees) payload.number_of_employees = parseInt(form.number_of_employees);
      if (form.management_experience_years) payload.management_experience_years = parseInt(form.management_experience_years);
      if (form.guarantor_name) payload.guarantor_name = form.guarantor_name;
      if (form.guarantor_net_worth) payload.guarantor_net_worth = parseFloat(form.guarantor_net_worth);
      if (form.proposed_rate) payload.proposed_rate = parseFloat(form.proposed_rate) / 100;
      if (form.proposed_term_months) payload.proposed_term_months = parseInt(form.proposed_term_months);
      if (form.collateral_type) payload.collateral_type = form.collateral_type;
      if (form.collateral_value) payload.collateral_value = parseFloat(form.collateral_value);

      const result = await api.createApplication(payload);
      onComplete(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setLoading(false);
    }
  };

  const inputClass = "w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-credit-500";
  const labelClass = "block text-sm font-medium text-gray-300 mb-1";

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">New Loan Application</h2>

      <form onSubmit={handleSubmit} className="max-w-4xl space-y-6">
        {/* Borrower Information */}
        <fieldset className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <legend className="text-lg font-semibold text-credit-400 px-2">Borrower Information</legend>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
            <div>
              <label className={labelClass}>Legal Name *</label>
              <input name="legal_name" value={form.legal_name} onChange={handleChange} required className={inputClass} placeholder="Acme Manufacturing Inc." />
            </div>
            <div>
              <label className={labelClass}>Industry</label>
              <input name="industry" value={form.industry} onChange={handleChange} className={inputClass} placeholder="Manufacturing" />
            </div>
            <div>
              <label className={labelClass}>SIC Code</label>
              <input name="sic_code" value={form.sic_code} onChange={handleChange} className={inputClass} placeholder="3400" />
            </div>
            <div>
              <label className={labelClass}>State</label>
              <input name="state" value={form.state} onChange={handleChange} className={inputClass} placeholder="CA" />
            </div>
            <div>
              <label className={labelClass}>Years in Business</label>
              <input name="years_in_business" type="number" value={form.years_in_business} onChange={handleChange} className={inputClass} />
            </div>
            <div>
              <label className={labelClass}>Annual Revenue ($)</label>
              <input name="annual_revenue" type="number" value={form.annual_revenue} onChange={handleChange} className={inputClass} />
            </div>
            <div>
              <label className={labelClass}>Number of Employees</label>
              <input name="number_of_employees" type="number" value={form.number_of_employees} onChange={handleChange} className={inputClass} />
            </div>
            <div>
              <label className={labelClass}>Management Experience (years)</label>
              <input name="management_experience_years" type="number" value={form.management_experience_years} onChange={handleChange} className={inputClass} />
            </div>
            <div>
              <label className={labelClass}>Guarantor Name</label>
              <input name="guarantor_name" value={form.guarantor_name} onChange={handleChange} className={inputClass} />
            </div>
            <div>
              <label className={labelClass}>Guarantor Net Worth ($)</label>
              <input name="guarantor_net_worth" type="number" value={form.guarantor_net_worth} onChange={handleChange} className={inputClass} />
            </div>
          </div>
        </fieldset>

        {/* Loan Details */}
        <fieldset className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <legend className="text-lg font-semibold text-credit-400 px-2">Loan Details</legend>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
            <div>
              <label className={labelClass}>Loan Type *</label>
              <select name="loan_type" value={form.loan_type} onChange={handleChange} className={inputClass}>
                <option value="term_loan">Term Loan</option>
                <option value="revolving_credit">Revolving Credit</option>
                <option value="commercial_mortgage">Commercial Mortgage</option>
                <option value="equipment_finance">Equipment Finance</option>
                <option value="construction">Construction</option>
                <option value="sba">SBA</option>
                <option value="bridge_loan">Bridge Loan</option>
                <option value="letters_of_credit">Letters of Credit</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Requested Amount ($) *</label>
              <input name="requested_amount" type="number" value={form.requested_amount} onChange={handleChange} required className={inputClass} placeholder="5000000" />
            </div>
            <div>
              <label className={labelClass}>Proposed Rate (%)</label>
              <input name="proposed_rate" type="number" step="0.01" value={form.proposed_rate} onChange={handleChange} className={inputClass} placeholder="6.50" />
            </div>
            <div>
              <label className={labelClass}>Term (months)</label>
              <input name="proposed_term_months" type="number" value={form.proposed_term_months} onChange={handleChange} className={inputClass} placeholder="60" />
            </div>
            <div className="md:col-span-2">
              <label className={labelClass}>Purpose</label>
              <textarea name="purpose" value={form.purpose} onChange={handleChange} rows={2} className={inputClass} placeholder="Equipment expansion and working capital" />
            </div>
            <div>
              <label className={labelClass}>Collateral Type</label>
              <input name="collateral_type" value={form.collateral_type} onChange={handleChange} className={inputClass} placeholder="Real Estate Commercial" />
            </div>
            <div>
              <label className={labelClass}>Collateral Value ($)</label>
              <input name="collateral_value" type="number" value={form.collateral_value} onChange={handleChange} className={inputClass} />
            </div>
          </div>
        </fieldset>

        {error && (
          <div className="bg-red-900/40 border border-red-700 rounded-lg p-4 text-sm text-red-300">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="bg-credit-600 hover:bg-credit-700 disabled:bg-gray-600 text-white font-medium px-6 py-3 rounded-lg transition"
        >
          {loading ? "Submitting..." : "Submit Application"}
        </button>
      </form>
    </div>
  );
}
