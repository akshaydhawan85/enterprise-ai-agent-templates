import React, { useState } from "react";
import { api } from "../api/client";

interface Props {
  onComplete: (result: Record<string, unknown>) => void;
}

const SERVICE_TYPES = [
  { value: "procedure", label: "Procedure" },
  { value: "medication", label: "Medication" },
  { value: "imaging", label: "Imaging" },
  { value: "dme", label: "Durable Medical Equipment" },
  { value: "inpatient", label: "Inpatient" },
  { value: "outpatient", label: "Outpatient" },
  { value: "behavioral_health", label: "Behavioral Health" },
  { value: "home_health", label: "Home Health" },
  { value: "genetic_testing", label: "Genetic Testing" },
  { value: "specialty_referral", label: "Specialty Referral" },
];

const URGENCY_OPTIONS = [
  { value: "standard", label: "Standard (14 days)" },
  { value: "urgent", label: "Urgent (24 hours)" },
  { value: "retrospective", label: "Retrospective (30 days)" },
];

const PAYER_OPTIONS = [
  { id: "unitedhealth", name: "UnitedHealthcare" },
  { id: "aetna", name: "Aetna" },
  { id: "cigna", name: "Cigna" },
  { id: "bluecross", name: "Blue Cross Blue Shield" },
];

export default function AuthRequestForm({ onComplete }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [dob, setDob] = useState("");
  const [gender, setGender] = useState("");
  const [payerId, setPayerId] = useState("unitedhealth");
  const [memberId, setMemberId] = useState("");
  const [groupNumber, setGroupNumber] = useState("");
  const [serviceType, setServiceType] = useState("procedure");
  const [urgency, setUrgency] = useState("standard");
  const [icd10Codes, setIcd10Codes] = useState("");
  const [cptCodes, setCptCodes] = useState("");
  const [medicationNames, setMedicationNames] = useState("");
  const [clinicalNotes, setClinicalNotes] = useState("");
  const [providerNpi, setProviderNpi] = useState("");
  const [providerName, setProviderName] = useState("");

  const selectedPayer = PAYER_OPTIONS.find((p) => p.id === payerId);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      const payload: Record<string, unknown> = {
        patient_first_name: firstName.trim(),
        patient_last_name: lastName.trim(),
        patient_date_of_birth: dob,
        payer_id: payerId,
        payer_name: selectedPayer?.name || payerId,
        member_id: memberId.trim(),
        service_type: serviceType,
        urgency,
      };

      if (gender) payload.patient_gender = gender;
      if (groupNumber.trim()) payload.group_number = groupNumber.trim();
      if (providerNpi.trim()) payload.requesting_provider_npi = providerNpi.trim();
      if (providerName.trim()) payload.requesting_provider_name = providerName.trim();
      if (clinicalNotes.trim()) payload.clinical_notes = clinicalNotes.trim();

      const icd10 = icd10Codes.split(",").map((c) => c.trim()).filter(Boolean);
      if (icd10.length) payload.icd10_codes = icd10;

      const cpt = cptCodes.split(",").map((c) => c.trim()).filter(Boolean);
      if (cpt.length) payload.cpt_codes = cpt;

      const meds = medicationNames.split(",").map((m) => m.trim()).filter(Boolean);
      if (meds.length) payload.medication_names = meds;

      const result = await api.createAuthRequest(payload);
      onComplete(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">New Prior Authorization Request</h2>

      <form onSubmit={handleSubmit} className="max-w-4xl space-y-6">
        {error && (
          <div className="bg-red-900/50 border border-red-700 rounded p-3 text-red-300 text-sm">
            {error}
          </div>
        )}

        {/* Patient Information */}
        <fieldset className="bg-gray-800 rounded-lg p-6">
          <legend className="text-lg font-semibold mb-4 px-2">Patient Information</legend>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">First Name *</label>
              <input
                type="text"
                required
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="Maria"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Last Name *</label>
              <input
                type="text"
                required
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="Garcia"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Date of Birth *</label>
              <input
                type="date"
                required
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Gender</label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
              >
                <option value="">Select...</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
        </fieldset>

        {/* Insurance / Payer */}
        <fieldset className="bg-gray-800 rounded-lg p-6">
          <legend className="text-lg font-semibold mb-4 px-2">Insurance / Payer</legend>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Payer *</label>
              <select
                value={payerId}
                onChange={(e) => setPayerId(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
              >
                {PAYER_OPTIONS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Member ID *</label>
              <input
                type="text"
                required
                value={memberId}
                onChange={(e) => setMemberId(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="UHC-12345"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Group Number</label>
              <input
                type="text"
                value={groupNumber}
                onChange={(e) => setGroupNumber(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="GRP-100"
              />
            </div>
          </div>
        </fieldset>

        {/* Service Details */}
        <fieldset className="bg-gray-800 rounded-lg p-6">
          <legend className="text-lg font-semibold mb-4 px-2">Service Details</legend>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Service Type *</label>
              <select
                value={serviceType}
                onChange={(e) => setServiceType(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
              >
                {SERVICE_TYPES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Urgency *</label>
              <select
                value={urgency}
                onChange={(e) => setUrgency(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
              >
                {URGENCY_OPTIONS.map((u) => (
                  <option key={u.value} value={u.value}>
                    {u.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">ICD-10 Codes</label>
              <input
                type="text"
                value={icd10Codes}
                onChange={(e) => setIcd10Codes(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="M17.0, E11.65"
              />
              <p className="text-xs text-gray-500 mt-1">Comma-separated diagnosis codes</p>
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">CPT Codes</label>
              <input
                type="text"
                value={cptCodes}
                onChange={(e) => setCptCodes(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="27447"
              />
              <p className="text-xs text-gray-500 mt-1">Comma-separated procedure codes</p>
            </div>
            <div className="col-span-2">
              <label className="block text-sm text-gray-400 mb-1">Medication Names</label>
              <input
                type="text"
                value={medicationNames}
                onChange={(e) => setMedicationNames(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="Keytruda, Metformin"
              />
              <p className="text-xs text-gray-500 mt-1">Comma-separated medication names (for medication requests)</p>
            </div>
          </div>
        </fieldset>

        {/* Provider + Notes */}
        <fieldset className="bg-gray-800 rounded-lg p-6">
          <legend className="text-lg font-semibold mb-4 px-2">Provider & Clinical Notes</legend>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Provider NPI</label>
              <input
                type="text"
                value={providerNpi}
                onChange={(e) => setProviderNpi(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="1234567890"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Provider Name</label>
              <input
                type="text"
                value={providerName}
                onChange={(e) => setProviderName(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="Dr. Sarah Johnson"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Clinical Notes</label>
            <textarea
              value={clinicalNotes}
              onChange={(e) => setClinicalNotes(e.target.value)}
              rows={5}
              className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none resize-y"
              placeholder="Patient presents with severe bilateral knee osteoarthritis. Failed conservative therapy including NSAIDs, physical therapy (12 weeks), and corticosteroid injections..."
            />
          </div>
        </fieldset>

        {/* Submit */}
        <div className="flex gap-4">
          <button
            type="submit"
            disabled={submitting}
            className={`px-6 py-3 rounded font-semibold transition-colors ${
              submitting
                ? "bg-gray-600 cursor-not-allowed"
                : "bg-clinical-600 hover:bg-clinical-700 text-white"
            }`}
          >
            {submitting ? "Submitting & Analyzing..." : "Create Auth Request"}
          </button>
        </div>

        {submitting && (
          <div className="bg-gray-800 rounded p-4 text-sm text-gray-400">
            The AI agent is analyzing this request against payer rules and clinical guidelines.
            This may take a moment...
          </div>
        )}
      </form>
    </div>
  );
}
