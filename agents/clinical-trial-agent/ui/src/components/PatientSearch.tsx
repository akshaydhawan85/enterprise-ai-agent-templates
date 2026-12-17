import { useState } from "react";
import { Link } from "react-router-dom";
import type { Patient, Condition, Medication, Observation, ConsentStatus } from "../types";
import {
  Search,
  User,
  Heart,
  Pill,
  Activity,
  ShieldCheck,
  ShieldX,
  AlertTriangle,
  Eye,
  EyeOff,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Patient Search
   - Search patients by MRN, name (de-identified), or condition
   - Results show de-identified data with consent status indicator
   - In production this would hit a FHIR endpoint; here we use mock data
     to demonstrate the UI patterns
   ----------------------------------------------------------------------- */

interface MockPatient extends Patient {
  consent_research: ConsentStatus;
}

// Mock de-identified patient records for demonstration
const MOCK_PATIENTS: MockPatient[] = [
  {
    patient_token: "PT-a1b2c3",
    age: 58,
    gender: "female",
    conditions: [
      { code: "254837009", display: "Non-small cell lung cancer", onset_date: "2024", clinical_status: "active" },
      { code: "73211009", display: "Type 2 Diabetes Mellitus", onset_date: "2019", clinical_status: "active" },
    ],
    medications: [
      { code: "583214", display: "Metformin 1000mg", status: "active", dosage: "1000mg twice daily" },
      { code: "1719291", display: "Carboplatin", status: "active", dosage: null },
    ],
    observations: [
      { code: "4548-4", display: "HbA1c", value: "7.2", unit: "%", effective_date: "2024" },
      { code: "6299-2", display: "BUN", value: "18", unit: "mg/dL", effective_date: "2024" },
    ],
    procedures: [],
    allergies: [{ code: "91936005", display: "Penicillin allergy", category: "medication", criticality: "high" }],
    state: "CA",
    consent_research: "granted" as ConsentStatus,
  },
  {
    patient_token: "PT-d4e5f6",
    age: 45,
    gender: "male",
    conditions: [
      { code: "44054006", display: "Type 2 Diabetes Mellitus", onset_date: "2020", clinical_status: "active" },
      { code: "38341003", display: "Hypertension", onset_date: "2018", clinical_status: "active" },
      { code: "414545008", display: "Ischemic heart disease", onset_date: "2022", clinical_status: "active" },
    ],
    medications: [
      { code: "583214", display: "Metformin 500mg", status: "active", dosage: "500mg twice daily" },
      { code: "197361", display: "Lisinopril 10mg", status: "active", dosage: "10mg once daily" },
      { code: "310429", display: "Atorvastatin 40mg", status: "active", dosage: "40mg once daily" },
    ],
    observations: [
      { code: "4548-4", display: "HbA1c", value: "8.1", unit: "%", effective_date: "2024" },
      { code: "2093-3", display: "Total Cholesterol", value: "245", unit: "mg/dL", effective_date: "2024" },
    ],
    procedures: [{ code: "33367005", display: "Cardiac catheterization", performed_date: "2022", status: "completed" }],
    allergies: [],
    state: "NY",
    consent_research: "granted" as ConsentStatus,
  },
  {
    patient_token: "PT-g7h8i9",
    age: 62,
    gender: "female",
    conditions: [
      { code: "254838004", display: "Breast cancer, stage II", onset_date: "2023", clinical_status: "active" },
      { code: "35489007", display: "Depression", onset_date: "2021", clinical_status: "active" },
    ],
    medications: [
      { code: "1946838", display: "Tamoxifen 20mg", status: "active", dosage: "20mg once daily" },
      { code: "321988", display: "Sertraline 50mg", status: "active", dosage: "50mg once daily" },
    ],
    observations: [
      { code: "718-7", display: "Hemoglobin", value: "11.8", unit: "g/dL", effective_date: "2024" },
      { code: "26464-8", display: "WBC", value: "6.2", unit: "K/uL", effective_date: "2024" },
    ],
    procedures: [{ code: "392021009", display: "Lumpectomy", performed_date: "2023", status: "completed" }],
    allergies: [{ code: "294505008", display: "Sulfonamide allergy", category: "medication", criticality: "low" }],
    state: "TX",
    consent_research: "granted" as ConsentStatus,
  },
  {
    patient_token: "PT-j0k1l2",
    age: 71,
    gender: "male",
    conditions: [
      { code: "93143009", display: "Leukemia, unspecified", onset_date: "2024", clinical_status: "active" },
    ],
    medications: [],
    observations: [
      { code: "718-7", display: "Hemoglobin", value: "9.1", unit: "g/dL", effective_date: "2024" },
      { code: "777-3", display: "Platelet count", value: "45", unit: "K/uL", effective_date: "2024" },
    ],
    procedures: [],
    allergies: [],
    state: "FL",
    consent_research: "denied" as ConsentStatus,
  },
  {
    patient_token: "PT-m3n4o5",
    age: 78,
    gender: "female",
    conditions: [
      { code: "26929004", display: "Alzheimer's disease", onset_date: "2022", clinical_status: "active" },
      { code: "38341003", display: "Hypertension", onset_date: "2010", clinical_status: "active" },
    ],
    medications: [
      { code: "1100184", display: "Donepezil 10mg", status: "active", dosage: "10mg once daily" },
      { code: "200340", display: "Amlodipine 5mg", status: "active", dosage: "5mg once daily" },
    ],
    observations: [
      { code: "30385-9", display: "MMSE Score", value: "18", unit: "score", effective_date: "2024" },
    ],
    procedures: [],
    allergies: [],
    state: "MA",
    consent_research: "expired" as ConsentStatus,
  },
];

export default function PatientSearch() {
  const [query, setQuery] = useState("");
  const [searchType, setSearchType] = useState<"token" | "condition">("token");
  const [results, setResults] = useState<MockPatient[]>([]);
  const [searched, setSearched] = useState(false);
  const [expandedToken, setExpandedToken] = useState<string | null>(null);
  const [showDeIdentified, setShowDeIdentified] = useState(true);

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearched(true);

    const q = query.toLowerCase().trim();
    if (!q) {
      setResults(MOCK_PATIENTS);
      return;
    }

    const filtered = MOCK_PATIENTS.filter((p) => {
      if (searchType === "token") {
        return p.patient_token.toLowerCase().includes(q);
      }
      // Search by condition display name
      return p.conditions.some((c) =>
        c.display.toLowerCase().includes(q),
      );
    });
    setResults(filtered);
  }

  const consentIcon = (status: ConsentStatus) => {
    switch (status) {
      case "granted":
        return <ShieldCheck className="h-4 w-4 text-green-600" />;
      case "denied":
        return <ShieldX className="h-4 w-4 text-red-600" />;
      case "withdrawn":
        return <AlertTriangle className="h-4 w-4 text-orange-500" />;
      case "expired":
        return <AlertTriangle className="h-4 w-4 text-gray-400" />;
      default:
        return null;
    }
  };

  const consentLabel = (status: ConsentStatus) => {
    switch (status) {
      case "granted": return "Research Consent: Granted";
      case "denied": return "Research Consent: Denied";
      case "withdrawn": return "Research Consent: Withdrawn";
      case "expired": return "Research Consent: Expired";
      default: return "Unknown";
    }
  };

  const consentColor = (status: ConsentStatus) => {
    switch (status) {
      case "granted": return "text-green-700 bg-green-50 ring-green-300";
      case "denied": return "text-red-700 bg-red-50 ring-red-300";
      case "withdrawn": return "text-orange-700 bg-orange-50 ring-orange-300";
      case "expired": return "text-gray-600 bg-gray-100 ring-gray-300";
      default: return "text-gray-600 bg-gray-100 ring-gray-300";
    }
  };

  return (
    <div className="space-y-6">
      {/* ---- Search Form ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <User className="h-5 w-5 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-700">
            Search Patient Records (De-Identified)
          </h2>
        </div>

        <form onSubmit={handleSearch} className="space-y-4">
          <div className="flex gap-3">
            <div className="flex rounded-lg border border-gray-300 text-xs overflow-hidden">
              <button
                type="button"
                onClick={() => setSearchType("token")}
                className={`px-3 py-2 transition-colors ${searchType === "token" ? "bg-brand-600 text-white" : "bg-white text-gray-600 hover:bg-gray-50"}`}
              >
                Patient Token / MRN
              </button>
              <button
                type="button"
                onClick={() => setSearchType("condition")}
                className={`px-3 py-2 transition-colors border-l border-gray-300 ${searchType === "condition" ? "bg-brand-600 text-white" : "bg-white text-gray-600 hover:bg-gray-50"}`}
              >
                Condition
              </button>
            </div>
          </div>

          <div className="flex gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={
                  searchType === "token"
                    ? "Enter patient token (e.g. PT-a1b2c3) or leave blank for all..."
                    : "Enter condition name (e.g. diabetes, cancer)..."
                }
                className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-brand-700"
            >
              Search
            </button>
          </div>
        </form>

        {/* De-identification toggle */}
        <div className="mt-3 flex items-center gap-2 text-xs text-gray-500">
          <button
            onClick={() => setShowDeIdentified(!showDeIdentified)}
            className="flex items-center gap-1 rounded px-2 py-1 hover:bg-gray-50 transition"
          >
            {showDeIdentified ? (
              <><EyeOff className="h-3.5 w-3.5" /> PHI Redacted</>
            ) : (
              <><Eye className="h-3.5 w-3.5" /> Showing Available Data</>
            )}
          </button>
          <span className="text-gray-300">|</span>
          <span>All patient data is de-identified per Safe Harbor</span>
        </div>
      </div>

      {/* ---- Results ---- */}
      {searched && (
        <div className="space-y-4">
          <p className="text-xs text-gray-500">
            {results.length} patient{results.length !== 1 ? "s" : ""} found
          </p>

          {results.length === 0 ? (
            <div className="rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
              <User className="mx-auto h-8 w-8 text-gray-300" />
              <p className="mt-2 text-sm text-gray-500">No patients match your search criteria.</p>
            </div>
          ) : (
            results.map((patient) => (
              <div
                key={patient.patient_token}
                className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden"
              >
                {/* Patient Header */}
                <div
                  className="flex items-center justify-between p-5 cursor-pointer hover:bg-gray-50 transition"
                  onClick={() =>
                    setExpandedToken(
                      expandedToken === patient.patient_token ? null : patient.patient_token,
                    )
                  }
                >
                  <div className="flex items-center gap-4">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-50 text-brand-600">
                      <User className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-gray-900 font-mono">
                        {patient.patient_token}
                      </p>
                      <p className="text-xs text-gray-500">
                        {patient.age !== null ? `Age: ${patient.age}` : "Age: N/A"} |{" "}
                        {patient.gender ?? "Unknown"} |{" "}
                        {patient.state ?? "State: N/A"}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    {/* Consent indicator */}
                    <span
                      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${consentColor(patient.consent_research)}`}
                    >
                      {consentIcon(patient.consent_research)}
                      {consentLabel(patient.consent_research)}
                    </span>

                    {/* Match action */}
                    {patient.consent_research === ("granted" as ConsentStatus) && (
                      <Link
                        to={`/matching?patient=${patient.patient_token}`}
                        className="rounded-lg bg-clinical-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-clinical-700 transition"
                        onClick={(e) => e.stopPropagation()}
                      >
                        Find Trials
                      </Link>
                    )}
                  </div>
                </div>

                {/* Expanded Details */}
                {expandedToken === patient.patient_token && (
                  <div className="border-t border-gray-100 bg-gray-50 p-5">
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                      {/* Conditions */}
                      <div>
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 mb-2">
                          <Heart className="h-3.5 w-3.5 text-red-400" />
                          Conditions ({patient.conditions.length})
                        </div>
                        {patient.conditions.length === 0 ? (
                          <p className="text-xs text-gray-400">None recorded</p>
                        ) : (
                          <ul className="space-y-1.5">
                            {patient.conditions.map((c, i) => (
                              <li key={i} className="text-xs">
                                <span className="font-medium text-gray-700">{c.display}</span>
                                <span className="ml-1 text-gray-400">
                                  ({c.code}) - {c.clinical_status}
                                </span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      {/* Medications */}
                      <div>
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 mb-2">
                          <Pill className="h-3.5 w-3.5 text-blue-400" />
                          Medications ({patient.medications.length})
                        </div>
                        {patient.medications.length === 0 ? (
                          <p className="text-xs text-gray-400">None recorded</p>
                        ) : (
                          <ul className="space-y-1.5">
                            {patient.medications.map((m, i) => (
                              <li key={i} className="text-xs">
                                <span className="font-medium text-gray-700">{m.display}</span>
                                {m.dosage && (
                                  <span className="ml-1 text-gray-400">- {m.dosage}</span>
                                )}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      {/* Observations */}
                      <div>
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 mb-2">
                          <Activity className="h-3.5 w-3.5 text-green-400" />
                          Lab Results ({patient.observations.length})
                        </div>
                        {patient.observations.length === 0 ? (
                          <p className="text-xs text-gray-400">None recorded</p>
                        ) : (
                          <ul className="space-y-1.5">
                            {patient.observations.map((o, i) => (
                              <li key={i} className="text-xs">
                                <span className="font-medium text-gray-700">{o.display}</span>
                                <span className="ml-1 text-gray-400">
                                  = {o.value ?? "N/A"} {o.unit ?? ""}
                                </span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      {/* Allergies */}
                      {patient.allergies.length > 0 && (
                        <div>
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 mb-2">
                            <AlertTriangle className="h-3.5 w-3.5 text-orange-400" />
                            Allergies ({patient.allergies.length})
                          </div>
                          <ul className="space-y-1.5">
                            {patient.allergies.map((a, i) => (
                              <li key={i} className="text-xs">
                                <span className="font-medium text-gray-700">{a.display}</span>
                                {a.criticality && (
                                  <span
                                    className={`ml-1 ${a.criticality === "high" ? "text-red-500 font-semibold" : "text-gray-400"}`}
                                  >
                                    ({a.criticality} risk)
                                  </span>
                                )}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Procedures */}
                      {patient.procedures.length > 0 && (
                        <div>
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 mb-2">
                            Procedures ({patient.procedures.length})
                          </div>
                          <ul className="space-y-1.5">
                            {patient.procedures.map((p, i) => (
                              <li key={i} className="text-xs">
                                <span className="font-medium text-gray-700">{p.display}</span>
                                {p.performed_date && (
                                  <span className="ml-1 text-gray-400">({p.performed_date})</span>
                                )}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* ---- Info Banner ---- */}
      {!searched && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-5">
          <div className="flex items-start gap-3">
            <ShieldCheck className="h-5 w-5 flex-shrink-0 text-blue-600 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-blue-800">
                HIPAA-Compliant Patient Search
              </p>
              <p className="mt-1 text-xs text-blue-700">
                All patient records are de-identified using Safe Harbor method before display.
                Patient tokens replace real identifiers. Ages are capped at 89. Geographic data
                is limited to state level. Search by patient token or medical condition to find
                eligible candidates for clinical trial matching.
              </p>
              <p className="mt-2 text-xs text-blue-600">
                Only patients with active research consent can be submitted for trial matching.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
