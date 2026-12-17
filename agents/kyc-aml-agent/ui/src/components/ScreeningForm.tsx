import React, { useState } from "react";
import { api } from "../api/client";

interface Props {
  onComplete: (result: Record<string, unknown>) => void;
}

export default function ScreeningForm({ onComplete }: Props) {
  const [form, setForm] = useState({
    full_name: "",
    date_of_birth: "",
    nationality: "",
    country_of_residence: "",
    id_document_type: "",
    id_document_number: "",
    address: "",
    business_type: "",
    industry: "",
    source_of_funds: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.full_name.trim()) {
      setError("Full name is required");
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      const data: Record<string, unknown> = { full_name: form.full_name };
      if (form.date_of_birth) data.date_of_birth = form.date_of_birth;
      if (form.nationality) data.nationality = form.nationality;
      if (form.country_of_residence) data.country_of_residence = form.country_of_residence;
      if (form.industry) data.industry = form.industry;
      if (form.business_type) data.business_type = form.business_type;
      if (form.source_of_funds) data.source_of_funds = form.source_of_funds;

      const result = await api.submitScreening(data);
      onComplete(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Screening failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Customer KYC Screening</h2>

      <form onSubmit={handleSubmit} className="max-w-3xl">
        <div className="bg-gray-800 rounded-lg p-6 space-y-6">
          <h3 className="text-lg font-semibold border-b border-gray-700 pb-2">Customer Information</h3>

          <div className="grid grid-cols-2 gap-4">
            <Field label="Full Name *" name="full_name" value={form.full_name} onChange={handleChange} placeholder="Enter full legal name" />
            <Field label="Date of Birth" name="date_of_birth" type="date" value={form.date_of_birth} onChange={handleChange} />
            <Field label="Nationality (ISO)" name="nationality" value={form.nationality} onChange={handleChange} placeholder="US, GB, RU..." maxLength={2} />
            <Field label="Country of Residence (ISO)" name="country_of_residence" value={form.country_of_residence} onChange={handleChange} placeholder="US, GB, RU..." maxLength={2} />
          </div>

          <h3 className="text-lg font-semibold border-b border-gray-700 pb-2 pt-2">Identification</h3>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">ID Document Type</label>
              <select name="id_document_type" value={form.id_document_type} onChange={handleChange} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm">
                <option value="">Select...</option>
                <option value="passport">Passport</option>
                <option value="national_id">National ID</option>
                <option value="drivers_license">Driver's License</option>
                <option value="tax_id">Tax ID</option>
              </select>
            </div>
            <Field label="ID Document Number" name="id_document_number" value={form.id_document_number} onChange={handleChange} placeholder="Document number" />
          </div>

          <h3 className="text-lg font-semibold border-b border-gray-700 pb-2 pt-2">Business Details</h3>

          <div className="grid grid-cols-2 gap-4">
            <Field label="Business Type" name="business_type" value={form.business_type} onChange={handleChange} placeholder="Corporation, LLC, Individual..." />
            <div>
              <label className="block text-sm text-gray-400 mb-1">Industry</label>
              <select name="industry" value={form.industry} onChange={handleChange} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm">
                <option value="">Select...</option>
                <option value="banking">Banking</option>
                <option value="real_estate_luxury">Real Estate (Luxury)</option>
                <option value="cryptocurrency">Cryptocurrency</option>
                <option value="money_service_business">Money Service Business</option>
                <option value="gambling">Gambling</option>
                <option value="precious_metals">Precious Metals</option>
                <option value="arms_defense">Arms / Defense</option>
                <option value="technology">Technology</option>
                <option value="healthcare">Healthcare</option>
                <option value="manufacturing">Manufacturing</option>
                <option value="consulting">Consulting</option>
                <option value="nonprofit_charity">Nonprofit / Charity</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">Address</label>
            <textarea name="address" value={form.address} onChange={handleChange} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm h-20" placeholder="Full address" />
          </div>

          <Field label="Source of Funds" name="source_of_funds" value={form.source_of_funds} onChange={handleChange} placeholder="Employment, investment, inheritance..." />
        </div>

        {error && (
          <div className="mt-4 bg-red-900/50 border border-red-700 rounded p-3 text-sm text-red-300">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="mt-6 bg-compliance-600 hover:bg-compliance-700 disabled:opacity-50 text-white px-6 py-3 rounded font-medium transition-colors"
        >
          {submitting ? "Running AI Screening..." : "Submit for KYC Screening"}
        </button>

        {submitting && (
          <p className="mt-3 text-sm text-gray-400">
            The AI agent is checking sanctions lists, PEP databases, adverse media, and analyzing transactions. This may take a few moments.
          </p>
        )}
      </form>
    </div>
  );
}

function Field({
  label, name, value, onChange, placeholder, type = "text", maxLength,
}: {
  label: string; name: string; value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  placeholder?: string; type?: string; maxLength?: number;
}) {
  return (
    <div>
      <label className="block text-sm text-gray-400 mb-1">{label}</label>
      <input
        type={type} name={name} value={value} onChange={onChange}
        placeholder={placeholder} maxLength={maxLength}
        className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm focus:border-compliance-500 focus:outline-none"
      />
    </div>
  );
}
