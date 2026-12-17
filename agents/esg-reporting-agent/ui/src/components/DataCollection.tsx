import { useState } from "react";

type Category = "environmental" | "social" | "governance";

const METRIC_FORMS: Record<Category, { name: string; unit: string; placeholder: string }[]> = {
  environmental: [
    { name: "Scope 1 Emissions", unit: "tCO2e", placeholder: "e.g., 10200" },
    { name: "Scope 2 Emissions", unit: "tCO2e", placeholder: "e.g., 4600" },
    { name: "Scope 3 Emissions", unit: "tCO2e", placeholder: "e.g., 33100" },
    { name: "Total Energy Consumption", unit: "MWh", placeholder: "e.g., 125000" },
    { name: "Renewable Energy %", unit: "%", placeholder: "e.g., 68" },
    { name: "Water Withdrawal", unit: "megalitres", placeholder: "e.g., 450" },
    { name: "Waste Generated", unit: "tonnes", placeholder: "e.g., 3200" },
    { name: "Waste Diverted from Landfill", unit: "%", placeholder: "e.g., 78" },
  ],
  social: [
    { name: "Total Employees", unit: "count", placeholder: "e.g., 5000" },
    { name: "Employee Turnover Rate", unit: "%", placeholder: "e.g., 12" },
    { name: "Safety Incident Rate (TRIR)", unit: "rate", placeholder: "e.g., 1.2" },
    { name: "Diversity %", unit: "%", placeholder: "e.g., 42" },
    { name: "Training Hours per Employee", unit: "hours", placeholder: "e.g., 35" },
    { name: "Living Wage Coverage", unit: "%", placeholder: "e.g., 95" },
    { name: "Gender Pay Ratio", unit: "ratio", placeholder: "e.g., 0.95" },
  ],
  governance: [
    { name: "Board Independence %", unit: "%", placeholder: "e.g., 85" },
    { name: "Board Gender Diversity %", unit: "%", placeholder: "e.g., 35" },
    { name: "Ethics Violations", unit: "count", placeholder: "e.g., 2" },
    { name: "ESG-Linked Compensation %", unit: "%", placeholder: "e.g., 20" },
    { name: "Anti-Corruption Training %", unit: "%", placeholder: "e.g., 92" },
    { name: "Data Privacy Incidents", unit: "count", placeholder: "e.g., 0" },
  ],
};

const CATEGORY_STYLES: Record<Category, string> = {
  environmental: "bg-emerald-600",
  social: "bg-indigo-600",
  governance: "bg-amber-600",
};

export default function DataCollection() {
  const [category, setCategory] = useState<Category>("environmental");
  const [year, setYear] = useState(2024);
  const [values, setValues] = useState<Record<string, string>>({});

  const handleChange = (name: string, value: string) => {
    setValues(prev => ({ ...prev, [name]: value }));
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Data Collection</h2>
        <p className="text-gray-500 mt-1">Input ESG metrics by category</p>
      </div>

      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          {(["environmental", "social", "governance"] as Category[]).map(c => (
            <button key={c} onClick={() => setCategory(c)}
              className={`px-4 py-2 rounded-lg text-sm font-medium capitalize ${category === c ? `${CATEGORY_STYLES[c]} text-white` : "bg-white border text-gray-600"}`}>
              {c}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <label className="text-sm">Year:</label>
          <select value={year} onChange={e => setYear(Number(e.target.value))} className="border rounded px-3 py-1.5 text-sm">
            {[2022, 2023, 2024].map(y => <option key={y}>{y}</option>)}
          </select>
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4 capitalize">{category} Metrics</h3>
        <div className="grid grid-cols-2 gap-4">
          {METRIC_FORMS[category].map(m => (
            <div key={m.name}>
              <label className="block text-sm font-medium text-gray-700 mb-1">{m.name}</label>
              <div className="flex">
                <input
                  type="number"
                  placeholder={m.placeholder}
                  value={values[m.name] || ""}
                  onChange={e => handleChange(m.name, e.target.value)}
                  className="flex-1 border rounded-l-lg px-3 py-2 text-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                />
                <span className="bg-gray-100 border border-l-0 rounded-r-lg px-3 py-2 text-sm text-gray-500">{m.unit}</span>
              </div>
            </div>
          ))}
        </div>
        <div className="flex gap-3 mt-6">
          <button className="px-6 py-2 bg-emerald-600 text-white rounded-lg font-medium">Save Data Points</button>
          <button className="px-6 py-2 border rounded-lg text-gray-600">Import CSV</button>
        </div>
      </div>
    </div>
  );
}
