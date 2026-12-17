import { useState } from "react";

type Step = "framework" | "data" | "generate" | "review";

const FRAMEWORKS = [
  { id: "gri", name: "GRI Standards", desc: "Universal sustainability reporting" },
  { id: "sasb", name: "SASB Standards", desc: "Industry-specific financial materiality" },
  { id: "tcfd", name: "TCFD Recommendations", desc: "Climate-related financial disclosures" },
  { id: "cdp", name: "CDP Questionnaire", desc: "Climate, water, and forest disclosures" },
  { id: "csrd", name: "EU CSRD / ESRS", desc: "European mandatory sustainability reporting" },
];

export default function ReportBuilder() {
  const [step, setStep] = useState<Step>("framework");
  const [selectedFw, setSelectedFw] = useState<string>("");
  const [year, setYear] = useState(2024);
  const [generating, setGenerating] = useState(false);

  const steps: { key: Step; label: string }[] = [
    { key: "framework", label: "Select Framework" },
    { key: "data", label: "Data Review" },
    { key: "generate", label: "Generate" },
    { key: "review", label: "Review & Publish" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Report Builder</h2>
        <p className="text-gray-500 mt-1">Generate framework-aligned sustainability reports</p>
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-2">
        {steps.map((s, i) => (
          <div key={s.key} className="flex items-center gap-2">
            <button
              onClick={() => setStep(s.key)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium ${step === s.key ? "bg-emerald-600 text-white" : "bg-white border text-gray-500"}`}
            >
              <span className="w-5 h-5 rounded-full bg-current/10 flex items-center justify-center text-xs">{i + 1}</span>
              {s.label}
            </button>
            {i < steps.length - 1 && <div className="w-8 h-px bg-gray-300" />}
          </div>
        ))}
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6">
        {step === "framework" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Select Reporting Framework</h3>
            <div className="grid grid-cols-2 gap-4 mb-6">
              {FRAMEWORKS.map(fw => (
                <button key={fw.id} onClick={() => setSelectedFw(fw.id)}
                  className={`p-4 rounded-lg border-2 text-left transition ${selectedFw === fw.id ? "border-emerald-500 bg-emerald-50" : "border-gray-200 hover:border-gray-300"}`}>
                  <div className="font-semibold">{fw.name}</div>
                  <div className="text-sm text-gray-500 mt-1">{fw.desc}</div>
                </button>
              ))}
            </div>
            <div className="flex items-center gap-4">
              <label className="text-sm font-medium">Reporting Year:</label>
              <select value={year} onChange={e => setYear(Number(e.target.value))} className="border rounded-lg px-3 py-2">
                {[2022, 2023, 2024].map(y => <option key={y} value={y}>{y}</option>)}
              </select>
            </div>
            <button onClick={() => setStep("data")} disabled={!selectedFw}
              className="mt-6 px-6 py-2 bg-emerald-600 text-white rounded-lg disabled:opacity-50">
              Next: Review Data
            </button>
          </div>
        )}

        {step === "data" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Data Availability Review</h3>
            <div className="space-y-3">
              {["Emissions (Scope 1, 2, 3)", "Energy consumption", "Water usage", "Waste data", "Workforce metrics", "Governance data"].map((item, i) => (
                <div key={item} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                  <span>{item}</span>
                  <span className={`text-sm font-medium ${i < 4 ? "text-emerald-600" : "text-yellow-600"}`}>
                    {i < 4 ? "Available" : "Partial"}
                  </span>
                </div>
              ))}
            </div>
            <div className="flex gap-3 mt-6">
              <button onClick={() => setStep("framework")} className="px-6 py-2 border rounded-lg">Back</button>
              <button onClick={() => setStep("generate")} className="px-6 py-2 bg-emerald-600 text-white rounded-lg">
                Next: Generate Report
              </button>
            </div>
          </div>
        )}

        {step === "generate" && (
          <div className="text-center py-8">
            <h3 className="text-lg font-semibold mb-4">Generate Report</h3>
            <p className="text-gray-500 mb-6">
              This will use AI to generate disclosure narratives for the{" "}
              {FRAMEWORKS.find(f => f.id === selectedFw)?.name} framework, run gap analysis,
              and produce a complete report for {year}.
            </p>
            <div className="flex flex-col items-center gap-4">
              <label className="flex items-center gap-2">
                <input type="checkbox" defaultChecked className="rounded" /> Include AI narratives
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" defaultChecked className="rounded" /> Include gap analysis
              </label>
            </div>
            <button onClick={() => { setGenerating(true); setTimeout(() => { setGenerating(false); setStep("review"); }, 2000); }}
              disabled={generating} className="mt-6 px-8 py-3 bg-emerald-600 text-white rounded-lg font-medium disabled:opacity-50">
              {generating ? "Generating..." : "Generate Report"}
            </button>
          </div>
        )}

        {step === "review" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Review Report</h3>
            <div className="space-y-4">
              <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-lg">
                <div className="font-semibold text-emerald-800">Report Generated Successfully</div>
                <div className="text-sm text-emerald-600 mt-1">
                  {FRAMEWORKS.find(f => f.id === selectedFw)?.name} report for {year}
                </div>
              </div>
              <div className="p-4 border rounded-lg">
                <h4 className="font-medium mb-2">Executive Summary</h4>
                <p className="text-sm text-gray-600">
                  This report presents our organization's sustainability performance for {year},
                  aligned with the {FRAMEWORKS.find(f => f.id === selectedFw)?.name} framework.
                  Key achievements include continued emissions reduction and expanded ESG data collection.
                </p>
              </div>
              <div className="flex gap-3">
                <button className="px-6 py-2 bg-emerald-600 text-white rounded-lg">Approve</button>
                <button className="px-6 py-2 bg-blue-600 text-white rounded-lg">Publish</button>
                <button className="px-6 py-2 border rounded-lg">Export PDF</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
