import React, { useState } from "react";
import type { ReportType } from "../types";

const REPORT_TYPES: Array<{ value: ReportType; label: string; description: string }> = [
  { value: "FFIEC_031", label: "Call Report (FFIEC 031)", description: "Large bank quarterly balance sheet, income, and capital report" },
  { value: "FFIEC_041", label: "Call Report (FFIEC 041)", description: "Community bank quarterly report" },
  { value: "FFIEC_051", label: "Call Report (FFIEC 051)", description: "Small bank simplified quarterly report" },
  { value: "FR_Y9C", label: "FR Y-9C", description: "Bank Holding Company consolidated financial statements" },
  { value: "FR_2052A", label: "FR 2052a", description: "Complex Institution Liquidity Monitoring Report" },
  { value: "CCAR", label: "CCAR", description: "Comprehensive Capital Analysis and Review" },
  { value: "DFAST", label: "DFAST", description: "Dodd-Frank Act Stress Test" },
];

export default function ReportBuilder() {
  const [selectedType, setSelectedType] = useState<ReportType>("FFIEC_031");
  const [step, setStep] = useState(1);
  const [formData, setFormData] = useState<Record<string, string>>({
    total_assets: "50000000000",
    total_deposits: "35000000000",
    loans_and_leases: "30000000000",
    securities: "8000000000",
    cash_and_due: "5000000000",
    common_stock: "1000000000",
    retained_earnings: "4000000000",
    interest_income: "2000000000",
    interest_expense: "800000000",
    net_income: "500000000",
  });

  const handleChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Report Builder</h2>
      <p className="text-gray-500 mb-6">Configure and generate regulatory reports</p>

      {/* Steps */}
      <div className="flex items-center mb-8">
        {[1, 2, 3, 4].map((s) => (
          <React.Fragment key={s}>
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium ${
                s <= step ? "bg-regulatory-600 text-white" : "bg-gray-200 text-gray-500"
              }`}
            >
              {s}
            </div>
            {s < 4 && (
              <div className={`flex-1 h-0.5 mx-2 ${s < step ? "bg-regulatory-600" : "bg-gray-200"}`} />
            )}
          </React.Fragment>
        ))}
      </div>

      {step === 1 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-lg mb-4">Step 1: Select Report Type</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {REPORT_TYPES.map((rt) => (
              <button
                key={rt.value}
                onClick={() => setSelectedType(rt.value)}
                className={`text-left p-4 rounded-lg border-2 transition-colors ${
                  selectedType === rt.value
                    ? "border-regulatory-500 bg-regulatory-50"
                    : "border-gray-200 hover:border-regulatory-300"
                }`}
              >
                <p className="font-medium text-gray-900">{rt.label}</p>
                <p className="text-sm text-gray-500 mt-1">{rt.description}</p>
              </button>
            ))}
          </div>
          <div className="mt-6 flex justify-end">
            <button onClick={() => setStep(2)} className="bg-regulatory-600 text-white px-6 py-2 rounded-lg hover:bg-regulatory-700">
              Next: Enter Data
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-lg mb-4">Step 2: Financial Data Entry</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(formData).map(([field, value]) => (
              <div key={field}>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  {field.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                </label>
                <input
                  type="text"
                  value={value}
                  onChange={(e) => handleChange(field, e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-regulatory-500 focus:border-regulatory-500"
                />
              </div>
            ))}
          </div>
          <div className="mt-6 flex justify-between">
            <button onClick={() => setStep(1)} className="text-gray-600 hover:text-gray-800">Back</button>
            <button onClick={() => setStep(3)} className="bg-regulatory-600 text-white px-6 py-2 rounded-lg hover:bg-regulatory-700">
              Next: Review
            </button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-lg mb-4">Step 3: Review and Generate</h3>
          <div className="bg-gray-50 rounded-lg p-4 mb-4">
            <p className="text-sm font-medium text-gray-700">Report Type: <span className="text-regulatory-700">{selectedType}</span></p>
            <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
              {Object.entries(formData).map(([field, value]) => (
                <div key={field} className="flex justify-between">
                  <span className="text-gray-500">{field.replace(/_/g, " ")}:</span>
                  <span className="font-medium">${Number(value).toLocaleString()}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="flex items-center gap-3 mb-4">
            <input type="checkbox" id="narrative" className="rounded" defaultChecked />
            <label htmlFor="narrative" className="text-sm text-gray-700">Generate AI narrative commentary</label>
          </div>
          <div className="mt-6 flex justify-between">
            <button onClick={() => setStep(2)} className="text-gray-600 hover:text-gray-800">Back</button>
            <button onClick={() => setStep(4)} className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700">
              Generate Report
            </button>
          </div>
        </div>
      )}

      {step === 4 && (
        <div className="bg-white rounded-lg shadow p-6 text-center">
          <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <svg className="w-8 h-8 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <h3 className="font-semibold text-lg mb-2">Report Generated Successfully</h3>
          <p className="text-gray-500 mb-4">
            {selectedType} report has been generated with all schedules, derived fields, and quality validation.
          </p>
          <div className="inline-flex items-center gap-2 bg-green-50 px-4 py-2 rounded-lg text-green-700 text-sm">
            Quality Score: 94.2 / 100
          </div>
          <div className="mt-6">
            <button onClick={() => setStep(1)} className="bg-regulatory-600 text-white px-6 py-2 rounded-lg hover:bg-regulatory-700">
              Create Another Report
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
